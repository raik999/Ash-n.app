from __future__ import annotations

import secrets
import string

from datetime import datetime, timedelta, timezone

from fastapi import status
from sqlalchemy.orm import Session

from entities.user import User
from middleware.error_middleware import AppError, NotFoundError
from services import email_service, user_service
from services.security_service import hash_password

LARGO_MINIMO = 8
LARGO_MAXIMO = 10

MAYUSCULAS = "".join(c for c in string.ascii_uppercase if c not in "OI")
MINUSCULAS = "".join(c for c in string.ascii_lowercase if c not in "l")
NUMEROS = "".join(c for c in string.digits if c not in "01")

ESPERA_ENTRE_PEDIDOS = timedelta(minutes=2)

_ULTIMO_PEDIDO: dict[int, tuple[datetime, str]] = {}

class DemasiadosPedidos(AppError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_message = "Espera un momento antes de pedir otra contrasena"

class CorreoNoEnviado(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_message = "No pudimos enviar el correo. Intenta de nuevo mas tarde"

def generar_contrasena_provisional() -> str:
    largo = LARGO_MINIMO + secrets.randbelow(LARGO_MAXIMO - LARGO_MINIMO + 1)

    caracteres = [
        secrets.choice(MAYUSCULAS),
        secrets.choice(MINUSCULAS),
        secrets.choice(NUMEROS),
    ]
    todos = MAYUSCULAS + MINUSCULAS + NUMEROS
    caracteres += [secrets.choice(todos) for _ in range(largo - len(caracteres))]

    secrets.SystemRandom().shuffle(caracteres)
    return "".join(caracteres)

def _revisar_espera(usuario: User, ahora: datetime) -> None:
    anterior = _ULTIMO_PEDIDO.get(usuario.id)
    if anterior is None:
        return

    cuando, hash_enviado = anterior

    if usuario.password_hash != hash_enviado:
        return

    falta = cuando + ESPERA_ENTRE_PEDIDOS - ahora
    if falta.total_seconds() > 0:
        segundos = int(falta.total_seconds()) + 1
        raise DemasiadosPedidos(
            "Ya te enviamos una contrasena provisional hace poco. Revisa tu "
            f"correo (tambien la carpeta de spam) o intenta de nuevo en {segundos} "
            "segundos",
            field="email",
        )

def recuperar_contrasena(db: Session, email: str) -> str:
    usuario = user_service.get_user_by_email(db, email)
    if usuario is None:
        raise NotFoundError("Ese correo no esta ligado a ninguna cuenta", field="email")

    ahora = datetime.now(timezone.utc)
    _revisar_espera(usuario, ahora)

    provisional = generar_contrasena_provisional()
    asunto, cuerpo = email_service.contrasena_provisional(
        usuario.name, usuario.username, provisional
    )

    if not email_service.enviar([usuario.email], asunto, cuerpo):
        raise CorreoNoEnviado()

    usuario.password_hash = hash_password(provisional)
    db.commit()

    _ULTIMO_PEDIDO[usuario.id] = (ahora, usuario.password_hash)
    return usuario.email
