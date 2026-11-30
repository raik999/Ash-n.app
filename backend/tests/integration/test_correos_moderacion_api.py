import pytest

from fastapi.testclient import TestClient
from sqlalchemy import select

from config.database import SessionLocal
from entities.user import User, UserRole
from index import app
from services import email_service

@pytest.fixture
def correos(monkeypatch):
    enviados: list[dict] = []

    def enviar_falso(destinatarios, asunto, cuerpo):
        enviados.append({"para": sorted(destinatarios), "asunto": asunto, "cuerpo": cuerpo})
        return True

    monkeypatch.setattr(email_service, "enviar", enviar_falso)
    return enviados

def _persona(nombre: str, *, admin: bool = False) -> TestClient:
    cliente = TestClient(app)
    respuesta = cliente.post(
        "/api/auth/register",
        json={
            "email": f"{nombre}@ubiobio.cl",
            "name": nombre.capitalize(),
            "username": nombre,
            "password": "Secreta123",
            "confirm_password": "Secreta123",
        },
    )
    assert respuesta.status_code == 201, respuesta.text

    if admin:
        with SessionLocal() as db:
            usuario = db.scalar(select(User).where(User.username == nombre))
            usuario.role = UserRole.ADMIN
            db.commit()

    cliente.headers.update({"Authorization": f"Bearer {respuesta.json()['access_token']}"})
    return cliente

def _publicar(cliente: TestClient, titulo: str) -> int:
    borrador = cliente.post(
        "/api/posts",
        json={"title": titulo, "description": f"Descripcion larga de {titulo}"},
    )
    post_id = borrador.json()["id"]
    assert cliente.post(f"/api/posts/{post_id}/publish").status_code == 200
    return post_id

def test_reportar_una_cuenta_avisa_a_todos_los_admins(client, correos):
    _persona("carla", admin=True)
    _persona("dani", admin=True)
    _persona("ana")
    beto = _persona("beto")

    respuesta = beto.post("/api/reports/users/ana", json={"motivo": "Copia obras ajenas"})

    assert respuesta.status_code == 201, respuesta.text
    assert len(correos) == 1
    assert correos[0]["para"] == ["carla@ubiobio.cl", "dani@ubiobio.cl"]
    assert correos[0]["asunto"] == "Reporte nuevo en Ashun: una cuenta"
    assert "@beto reporto una cuenta" in correos[0]["cuerpo"]
    assert "Cuenta reportada: @ana (Ana)" in correos[0]["cuerpo"]
    assert "Motivo que escribio: Copia obras ajenas" in correos[0]["cuerpo"]

def test_reportar_una_publicacion_incluye_de_que_publicacion_se_trata(client, correos):
    _persona("carla", admin=True)
    ana = _persona("ana")
    beto = _persona("beto")
    post_id = _publicar(ana, "Retrato al oleo")

    respuesta = beto.post(f"/api/reports/posts/{post_id}", json={})

    assert respuesta.status_code == 201, respuesta.text
    assert correos[0]["para"] == ["carla@ubiobio.cl"]
    assert f"Publicacion #{post_id} de @ana" in correos[0]["cuerpo"]
    assert 'Contenido: "Retrato al oleo"' in correos[0]["cuerpo"]
    assert "Motivo que escribio" not in correos[0]["cuerpo"]

def test_si_no_hay_admins_el_reporte_se_guarda_pero_no_sale_correo(client, correos):
    _persona("ana")
    beto = _persona("beto")

    respuesta = beto.post("/api/reports/users/ana", json={})

    assert respuesta.status_code == 201
    assert correos == []

def test_suspender_le_avisa_a_la_cuenta_suspendida(client, correos):
    carla = _persona("carla", admin=True)
    _persona("ana")

    respuesta = carla.post(
        "/api/admin/users/ana/sancion", json={"dias": 1, "motivo": "Spam en comentarios"}
    )

    assert respuesta.status_code == 200, respuesta.text
    assert len(correos) == 1
    assert correos[0]["para"] == ["ana@ubiobio.cl"]
    assert correos[0]["asunto"] == "Tu cuenta de Ashun fue suspendida temporalmente"
    assert "suspendio tu cuenta por 1 dia." in correos[0]["cuerpo"]
    assert "Motivo indicado: Spam en comentarios" in correos[0]["cuerpo"]

@pytest.mark.parametrize("dias", [0, 366])
def test_una_suspension_con_dias_invalidos_no_manda_correo(client, correos, dias):
    carla = _persona("carla", admin=True)
    _persona("ana")

    respuesta = carla.post("/api/admin/users/ana/sancion", json={"dias": dias})

    assert respuesta.status_code == 422
    assert correos == []

def test_no_se_puede_suspender_a_otra_admin_ni_sale_correo(client, correos):
    carla = _persona("carla", admin=True)
    _persona("dani", admin=True)

    respuesta = carla.post("/api/admin/users/dani/sancion", json={"dias": 1})

    assert respuesta.status_code == 403
    assert "otro administrador" in respuesta.json()["detail"]
    assert correos == []

def test_quien_no_es_admin_no_puede_suspender(client, correos):
    beto = _persona("beto")
    _persona("ana")

    respuesta = beto.post("/api/admin/users/ana/sancion", json={"dias": 1})

    assert respuesta.status_code == 403
    assert correos == []

def test_si_un_admin_borra_una_publicacion_le_avisa_a_su_autora(client, correos):
    carla = _persona("carla", admin=True)
    ana = _persona("ana")
    post_id = _publicar(ana, "Paisaje nocturno")

    respuesta = carla.delete(f"/api/posts/{post_id}")

    assert respuesta.status_code == 200, respuesta.text
    assert correos[0]["para"] == ["ana@ubiobio.cl"]
    assert correos[0]["asunto"] == "Un administrador elimino una de tus publicaciones"
    assert 'Se trataba de: "Paisaje nocturno"' in correos[0]["cuerpo"]

def test_si_la_autora_borra_su_propia_publicacion_no_hay_correo(client, correos):
    ana = _persona("ana")
    post_id = _publicar(ana, "Boceto")

    assert ana.delete(f"/api/posts/{post_id}").status_code == 200
    assert correos == []

def test_si_un_admin_elimina_una_cuenta_el_aviso_llega_al_correo_que_tenia(client, correos):
    carla = _persona("carla", admin=True)
    _persona("ana")

    respuesta = carla.delete("/api/admin/users/ana")

    assert respuesta.status_code == 200, respuesta.text
    assert correos[0]["para"] == ["ana@ubiobio.cl"]
    assert correos[0]["asunto"] == "Tu cuenta de Ashun fue eliminada"
