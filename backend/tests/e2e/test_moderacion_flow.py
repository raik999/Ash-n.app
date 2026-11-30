from datetime import datetime, timedelta, timezone

import pytest

from sqlalchemy import select

CLAVE = "Secreta123"

def _crear_admin(api, username: str) -> None:
    from config.database import SessionLocal
    from entities.user import User, UserRole

    respuesta = api.post(
        "/api/auth/register",
        json={
            "email": f"{username}@ubiobio.cl",
            "name": username.capitalize(),
            "username": username,
            "password": CLAVE,
            "confirm_password": CLAVE,
        },
    )
    assert respuesta.status_code == 201, respuesta.text

    with SessionLocal() as db:
        usuario = db.scalar(select(User).where(User.username == username))
        usuario.role = UserRole.ADMIN
        db.commit()

@pytest.fixture
def moderacion(recorrido, api):
    _crear_admin(api, "carla")
    _crear_admin(api, "dani")
    return recorrido("moderacion")

def test_el_recorrido_de_moderacion_funciona(moderacion):
    pasos = [paso["nombre"] for paso in moderacion["pasos"]]
    assert pasos == [
        "Ana y Beto crean sus cuentas",
        "Beto no ve las opciones de administracion",
        "Beto reporta la cuenta de Ana",
        "No puede reportarla dos veces",
        "Carla, administradora, no puede suspender a otra administradora",
        "Carla suspende a Ana por 1 dia",
        "Ana se equivoca de contrasena",
        "Con la contrasena correcta ve que esta suspendida",
    ]
    assert all(paso["estado"] == "ok" for paso in moderacion["pasos"])

def test_la_suspension_quedo_guardada_por_un_dia(moderacion):
    from config.database import SessionLocal
    from entities.user import User

    datos = moderacion["datos"]

    with SessionLocal() as db:
        ana = db.scalar(select(User).where(User.username == datos["ana"]["username"]))
        dani = db.scalar(select(User).where(User.username == "dani"))

        assert ana.banned_reason == datos["motivo_sancion"]

        falta = ana.banned_until - datetime.now(timezone.utc)
        assert timedelta(hours=23) < falta <= timedelta(days=1)

        assert dani.banned_until is None

def test_el_reporte_quedo_guardado_una_sola_vez(moderacion):
    from config.database import SessionLocal
    from entities.report import TIPO_USUARIO, Report
    from entities.user import User

    datos = moderacion["datos"]

    with SessionLocal() as db:
        ana = db.scalar(select(User).where(User.username == datos["ana"]["username"]))
        beto = db.scalar(select(User).where(User.username == datos["beto"]["username"]))
        reportes = db.scalars(select(Report).where(Report.target_user_id == ana.id)).all()

    assert len(reportes) == 1
    assert reportes[0].reporter_id == beto.id
    assert reportes[0].kind == TIPO_USUARIO
    assert reportes[0].motivo == datos["motivo_reporte"]

def test_ana_sigue_sin_poder_entrar_por_la_api(moderacion, api):
    ana = moderacion["datos"]["ana"]

    respuesta = api.post(
        "/api/auth/login",
        json={"identifier": ana["username"], "password": ana["password"]},
    )

    assert respuesta.status_code == 403
    assert "suspendida" in respuesta.json()["detail"]
