from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from services import email_service, password_reset_service as recuperar
from services.security_service import verify_password

AHORA = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)

class BaseFalsa:
    def __init__(self):
        self.commits = 0

    def commit(self):
        self.commits += 1

def _usuario(user_id: int = 1, password_hash: str = "hash-original"):
    return SimpleNamespace(
        id=user_id,
        name="Ana",
        username="ana",
        email="ana@ubiobio.cl",
        password_hash=password_hash,
    )

@pytest.fixture(autouse=True)
def sin_pedidos_anteriores():
    recuperar._ULTIMO_PEDIDO.clear()
    yield
    recuperar._ULTIMO_PEDIDO.clear()

@pytest.fixture
def ana(monkeypatch):
    usuario = _usuario()
    enviados = []

    monkeypatch.setattr(
        recuperar.user_service,
        "get_user_by_email",
        lambda db, correo: usuario if correo == usuario.email else None,
    )

    def enviar_falso(destinatarios, asunto, cuerpo):
        enviados.append(cuerpo)
        return True

    monkeypatch.setattr(email_service, "enviar", enviar_falso)
    usuario.enviados = enviados
    return usuario

def test_mide_entre_8_y_10_y_salen_los_tres_largos():
    largos = {len(recuperar.generar_contrasena_provisional()) for _ in range(300)}

    assert largos == {8, 9, 10}

def test_solo_tiene_letras_y_numeros_y_al_menos_uno_de_cada_tipo():
    for _ in range(500):
        clave = recuperar.generar_contrasena_provisional()

        assert clave.isascii() and clave.isalnum()
        assert any(c.isupper() for c in clave)
        assert any(c.islower() for c in clave)
        assert any(c.isdigit() for c in clave)

def test_no_usa_caracteres_que_se_confunden_al_leerlos():
    juntas = "".join(recuperar.generar_contrasena_provisional() for _ in range(500))

    assert not set(juntas) & set("O0Il1")

def test_no_se_repiten():
    claves = [recuperar.generar_contrasena_provisional() for _ in range(300)]

    assert len(set(claves)) == len(claves)

def test_un_pedido_nuevo_no_tiene_que_esperar():
    recuperar._revisar_espera(_usuario(), AHORA)

def test_dentro_de_los_2_minutos_hay_que_esperar():
    usuario = _usuario()
    recuperar._ULTIMO_PEDIDO[usuario.id] = (AHORA, usuario.password_hash)

    with pytest.raises(recuperar.DemasiadosPedidos) as error:
        recuperar._revisar_espera(usuario, AHORA + timedelta(seconds=30))

    assert error.value.status_code == 429
    assert error.value.field == "email"
    assert "91 segundos" in error.value.message

def test_pasados_los_2_minutos_ya_se_puede():
    usuario = _usuario()
    recuperar._ULTIMO_PEDIDO[usuario.id] = (AHORA, usuario.password_hash)

    recuperar._revisar_espera(usuario, AHORA + recuperar.ESPERA_ENTRE_PEDIDOS)

def test_si_la_contrasena_ya_cambio_no_hay_que_esperar():
    usuario = _usuario(password_hash="hash-que-ella-eligio-despues")
    recuperar._ULTIMO_PEDIDO[usuario.id] = (AHORA, "hash-de-la-provisional")

    recuperar._revisar_espera(usuario, AHORA + timedelta(seconds=10))

def test_un_correo_sin_cuenta_avisa_en_el_campo_email(ana):
    from middleware.error_middleware import NotFoundError

    with pytest.raises(NotFoundError) as error:
        recuperar.recuperar_contrasena(BaseFalsa(), "nadie@ubiobio.cl")

    assert error.value.field == "email"
    assert ana.enviados == []

def test_la_contrasena_del_correo_es_la_que_queda_guardada(ana):
    base = BaseFalsa()

    destino = recuperar.recuperar_contrasena(base, "ana@ubiobio.cl")

    assert destino == "ana@ubiobio.cl"
    assert base.commits == 1

    linea = next(l for l in ana.enviados[0].splitlines() if l.startswith("    "))
    provisional = linea.strip()

    assert verify_password(provisional, ana.password_hash)
    assert recuperar._ULTIMO_PEDIDO[ana.id][1] == ana.password_hash

def test_si_el_correo_falla_no_cambia_nada(ana, monkeypatch):
    monkeypatch.setattr(email_service, "enviar", lambda *args: False)
    base = BaseFalsa()

    with pytest.raises(recuperar.CorreoNoEnviado) as error:
        recuperar.recuperar_contrasena(base, "ana@ubiobio.cl")

    assert error.value.status_code == 503
    assert ana.password_hash == "hash-original"
    assert base.commits == 0
    assert ana.id not in recuperar._ULTIMO_PEDIDO
