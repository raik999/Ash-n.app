from __future__ import annotations
from datetime import datetime, timezone
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from entities.chat import Chat
from entities.message import Message
from entities.user import User
from middleware.error_middleware import NotFoundError, ValidationError
from services import user_service

def get_chat(
    db: Session,
    user: User,
    chat_id: int | None = None,
    *,
    con: User | None = None,
    obligatorio: bool = True,
) -> Chat | None:
    if con is not None:
        a, b = Chat.ordenar(user.id, con.id)
        chat = db.scalar(select(Chat).where(Chat.user_a_id == a, Chat.user_b_id == b))
    elif chat_id is not None:
        chat = db.get(Chat, chat_id)
    else:
        raise ValueError("Indica el numero del chat o con quien es")

    if chat is None or not chat.participa(user.id):
        if obligatorio:
            raise NotFoundError("Ese chat no existe")
        return None

    return chat

def _otra_persona(db: Session, user: User, username: str) -> User:
    otro = user_service.get_user_by_username(db, username)

    if otro is None:
        raise NotFoundError("Ese usuario no existe")

    if otro.id == user.id:
        raise ValidationError("No puedes abrir un chat contigo mismo")

    return otro

def create_chat(db: Session, user: User, username: str) -> tuple[Chat, bool]:
    otro = _otra_persona(db, user, username)

    existente = get_chat(db, user, con=otro, obligatorio=False)
    if existente is not None:
        return existente, False

    a, b = Chat.ordenar(user.id, otro.id)
    chat = Chat(user_a_id=a, user_b_id=b)
    db.add(chat)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return get_chat(db, user, con=otro), False

    db.refresh(chat)
    return chat, True

def list_chats(db: Session, user: User) -> list[tuple[Chat, Message | None, int]]:
    chats = list(
        db.scalars(
            select(Chat).where(
                (Chat.user_a_id == user.id) | (Chat.user_b_id == user.id)
            )
        ).all()
    )

    if not chats:
        return []

    ids = [chat.id for chat in chats]

    ultimos_ids = db.scalars(
        select(func.max(Message.id))
        .where(Message.chat_id.in_(ids))
        .group_by(Message.chat_id)
    ).all()

    ultimos: dict[int, Message] = {}
    if ultimos_ids:
        for mensaje in db.scalars(
            select(Message).where(Message.id.in_(list(ultimos_ids)))
        ).all():
            ultimos[mensaje.chat_id] = mensaje

    sin_leer: dict[int, int] = {}
    for chat in chats:
        marca = chat.leido_de(user.id)

        condiciones = [Message.chat_id == chat.id, Message.user_id != user.id]
        if marca is not None:
            condiciones.append(Message.created_at > marca)

        sin_leer[chat.id] = (
            db.scalar(select(func.count()).select_from(Message).where(*condiciones)) or 0
        )

    def cuando(chat: Chat) -> datetime:
        ultimo = ultimos.get(chat.id)
        if ultimo is not None and ultimo.created_at is not None:
            return ultimo.created_at
        return chat.created_at

    chats.sort(key=cuando, reverse=True)

    return [(chat, ultimos.get(chat.id), sin_leer.get(chat.id, 0)) for chat in chats]

def count_unread_chats(db: Session, user: User) -> int:
    return sum(1 for _, _, no_leidos in list_chats(db, user) if no_leidos > 0)

MAX_MENSAJES = 200

def list_messages(db: Session, user: User, chat_id: int) -> list[Message]:
    chat = get_chat(db, user, chat_id)

    recientes = list(
        db.scalars(
            select(Message)
            .where(Message.chat_id == chat.id)
            .order_by(Message.id.desc())
            .limit(MAX_MENSAJES)
        ).all()
    )

    recientes.reverse()
    return recientes

def mark_read(db: Session, user: User, chat_id: int) -> Chat:
    chat = get_chat(db, user, chat_id)

    chat.marcar_leido(user.id, datetime.now(timezone.utc))
    db.commit()
    db.refresh(chat)

    return chat

def send_message(db: Session, user: User, chat_id: int, text: str) -> Message:
    chat = get_chat(db, user, chat_id)

    mensaje = Message(chat_id=chat.id, user_id=user.id, text=text)
    db.add(mensaje)

    chat.marcar_leido(user.id, datetime.now(timezone.utc))

    db.commit()
    db.refresh(mensaje)

    return mensaje

def delete_chat(db: Session, user: User, chat_id: int) -> list[int]:
    chat = get_chat(db, user, chat_id)

    participantes = [chat.user_a_id, chat.user_b_id]

    db.delete(chat)
    db.commit()

    return participantes
