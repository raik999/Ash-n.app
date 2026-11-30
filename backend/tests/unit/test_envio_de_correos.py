import logging
import smtplib

import pytest

from config.settings import settings
from services import email_service

class ServidorFalso:
    creados: list["ServidorFalso"] = []
    falla_al_entrar: Exception | None = None

    def __init__(self, host, port, timeout=None):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.uso_tls = False
        self.sesion = None
        self.enviados = []
        ServidorFalso.creados.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def starttls(self):
        self.uso_tls = True

    def login(self, usuario, clave):
        if ServidorFalso.falla_al_entrar is not None:
            raise ServidorFalso.falla_al_entrar
        self.sesion = (usuario, clave)

    def send_message(self, mensaje):
        self.enviados.append(mensaje)

@pytest.fixture
def servidor(monkeypatch):
    ServidorFalso.creados = []
    ServidorFalso.falla_al_entrar = None
    monkeypatch.setattr(email_service.smtplib, "SMTP", ServidorFalso)
    return ServidorFalso

@pytest.fixture
def con_gmail(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.gmail.com")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_username", "ashun.pruebas@gmail.com")
    monkeypatch.setattr(settings, "smtp_password", "clave-de-aplicacion")
    monkeypatch.setattr(settings, "smtp_from", "Ashun <ashun.pruebas@gmail.com>")
    monkeypatch.setattr(settings, "smtp_use_tls", True)

@pytest.fixture
def sin_configurar(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "")
    monkeypatch.setattr(settings, "smtp_username", "")

def test_con_gmail_se_conecta_usa_tls_e_inicia_sesion(servidor, con_gmail):
    enviado = email_service.enviar(["ana@ubiobio.cl"], "Asunto", "Cuerpo")

    assert enviado is True
    assert len(servidor.creados) == 1

    conexion = servidor.creados[0]
    assert (conexion.host, conexion.port) == ("smtp.gmail.com", 587)
    assert conexion.uso_tls is True
    assert conexion.sesion == ("ashun.pruebas@gmail.com", "clave-de-aplicacion")

def test_el_correo_sale_con_remitente_destinatarios_y_tildes(servidor, con_gmail):
    email_service.enviar(
        ["ana@ubiobio.cl", "beto@ubiobio.cl"],
        "Tu contraseña provisional de Ashün",
        "Hola Ana: aquí está tu contraseña.",
    )

    mensaje = servidor.creados[0].enviados[0]
    assert mensaje["From"] == "Ashun <ashun.pruebas@gmail.com>"
    assert mensaje["To"] == "ana@ubiobio.cl, beto@ubiobio.cl"
    assert mensaje["Subject"] == "Tu contraseña provisional de Ashün"
    assert "aquí está tu contraseña" in mensaje.get_content()

def test_sin_tls_no_llama_a_starttls(servidor, con_gmail, monkeypatch):
    monkeypatch.setattr(settings, "smtp_use_tls", False)

    email_service.enviar(["ana@ubiobio.cl"], "Asunto", "Cuerpo")

    assert servidor.creados[0].uso_tls is False

def test_si_gmail_rechaza_la_clave_devuelve_false(servidor, con_gmail, caplog):
    servidor.falla_al_entrar = smtplib.SMTPAuthenticationError(535, b"Clave incorrecta")

    with caplog.at_level(logging.WARNING, logger="ashun"):
        enviado = email_service.enviar(["ana@ubiobio.cl"], "Asunto", "Cuerpo")

    assert enviado is False
    assert "No se pudo enviar el correo" in caplog.text

def test_sin_smtp_configurado_solo_lo_escribe_en_el_registro(servidor, sin_configurar, caplog):
    with caplog.at_level(logging.INFO, logger="ashun"):
        enviado = email_service.enviar(["ana@ubiobio.cl"], "Asunto de prueba", "Hola Ana")

    assert enviado is True
    assert servidor.creados == []
    assert "no enviado: falta configurar SMTP" in caplog.text
    assert "Asunto de prueba" in caplog.text
    assert "Hola Ana" in caplog.text

def test_sin_usuario_no_cuenta_como_configurado(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.gmail.com")
    monkeypatch.setattr(settings, "smtp_username", "")

    assert email_service.esta_configurado() is False

@pytest.mark.parametrize("destinatarios", [[], [""], ["   "]])
def test_sin_destinatarios_no_se_envia_nada(servidor, con_gmail, destinatarios):
    assert email_service.enviar(destinatarios, "Asunto", "Cuerpo") is False
    assert servidor.creados == []

def test_el_correo_de_contrasena_provisional_trae_los_datos():
    asunto, cuerpo = email_service.contrasena_provisional("Ana", "ana", "Kd7mPq3x")

    assert "contraseña provisional" in asunto
    assert cuerpo.startswith("Hola Ana:")
    assert "@ana" in cuerpo
    assert "\n    Kd7mPq3x\n" in cuerpo

@pytest.mark.parametrize("dias, texto", [(1, "por 1 dia."), (3, "por 3 dias.")])
def test_el_aviso_de_suspension_usa_singular_y_plural(dias, texto):
    _, cuerpo = email_service.aviso_de_sancion("Ana", dias, "2 de diciembre de 2026", None)

    assert texto in cuerpo
    assert "Motivo indicado" not in cuerpo

def test_el_aviso_de_suspension_incluye_el_motivo_si_hay():
    _, cuerpo = email_service.aviso_de_sancion("Ana", 1, "2 de diciembre de 2026", "Spam")

    assert "Motivo indicado: Spam" in cuerpo
