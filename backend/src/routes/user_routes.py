from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session
from config.database import get_db
from controller import (
    affinity_controller,
    portfolio_controller,
    post_controller,
    search_controller,
    user_controller,
)
from entities.user import User
from middleware.auth_middleware import get_current_user, get_current_user_optional
from validations.auth_validation import MessageResponse
from validations.feed_validation import AgradoResponse
from validations.post_validation import PostSummaryResponse
from validations.search_validation import AddSearchRequest, SearchHistoryEntry
from validations.portfolio_validation import PortfolioSummaryResponse
from validations.user_validation import (
    AvatarResponse,
    ChangePasswordRequest,
    DeleteAccountRequest,
    PublicUserResponse,
    UpdateProfileRequest,
    UserResponse,
    UserSummaryResponse,
)

router = APIRouter(prefix="/api/users", tags=["Usuarios"])

@router.patch(
    "/me",
    response_model=UserResponse,
    response_model_by_alias=True,
    summary="Actualizar mi perfil",
)
def update_my_profile(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    return user_controller.update_my_profile(db, current_user, payload)

@router.post(
    "/me/avatar",
    response_model=AvatarResponse,
    summary="Subir mi foto de perfil",
)
async def upload_my_avatar(
    file: UploadFile = File(..., description="Imagen JPG, PNG, WEBP o GIF"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AvatarResponse:
    content = await file.read()

    return await run_in_threadpool(
        user_controller.upload_my_avatar,
        db=db,
        current_user=current_user,
        filename=file.filename or "avatar",
        content_type=file.content_type or "application/octet-stream",
        content=content,
    )

@router.patch(
    "/me/password",
    response_model=MessageResponse,
    summary="Cambiar mi contrasena",
)
def change_my_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    return user_controller.change_my_password(
        db, current_user, payload.current_password, payload.new_password
    )

@router.delete(
    "/me",
    response_model=MessageResponse,
    summary="Eliminar mi cuenta (irreversible)",
)
def delete_my_account(
    payload: DeleteAccountRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    return user_controller.delete_my_account(db, current_user, payload.password)

@router.delete(
    "/me/avatar",
    response_model=UserResponse,
    response_model_by_alias=True,
    summary="Quitar mi foto de perfil",
)
def delete_my_avatar(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    return user_controller.delete_my_avatar(db, current_user)

@router.get(
    "/me/searches",
    response_model=list[SearchHistoryEntry],
    summary="Mis busquedas recientes",
)
def list_my_searches(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SearchHistoryEntry]:
    return search_controller.list_my_searches(db, current_user)

@router.post(
    "/me/searches",
    response_model=list[SearchHistoryEntry],
    summary="Guardar una busqueda en mi historial",
)
def add_my_search(
    payload: AddSearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SearchHistoryEntry]:
    return search_controller.add_my_search(db, current_user, payload)

@router.delete(
    "/me/searches",
    response_model=MessageResponse,
    summary="Eliminar todas mis busquedas",
)
def clear_my_searches(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    return search_controller.clear_my_searches(db, current_user)

@router.get(
    "/me/agrados",
    response_model=list[UserSummaryResponse],
    summary="Los usuarios de mi agrado",
)
def list_my_affinities(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[UserSummaryResponse]:
    return affinity_controller.listar(db, current_user)

@router.get(
    "/{username}/agrado",
    response_model=AgradoResponse,
    summary="Saber si un usuario es de mi agrado",
)
def get_affinity(
    username: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgradoResponse:
    return affinity_controller.estado(db, current_user, username)

@router.post(
    "/{username}/agrado",
    response_model=AgradoResponse,
    summary="Marcar a un usuario como de mi agrado",
)
def add_affinity(
    username: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgradoResponse:
    return affinity_controller.marcar(db, current_user, username)

@router.delete(
    "/{username}/agrado",
    response_model=AgradoResponse,
    summary="Quitar a un usuario de mi agrado",
)
def remove_affinity(
    username: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgradoResponse:
    return affinity_controller.desmarcar(db, current_user, username)

@router.get(
    "",
    response_model=list[UserSummaryResponse],
    summary="Buscar artistas por nombre de usuario",
)
def search_users(
    q: str = Query(default="", max_length=30, description="Inicio del nombre de usuario"),
    limit: int = Query(default=20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[UserSummaryResponse]:
    return search_controller.search_users(db, q, limit)

@router.get(
    "/{username}/posts",
    response_model=list[PostSummaryResponse],
    summary="Las publicaciones de un artista",
)
def list_user_posts(
    username: str,
    viewer: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> list[PostSummaryResponse]:
    return post_controller.list_user_posts(db, username, viewer)

@router.get(
    "/{username}",
    response_model=PublicUserResponse,
    response_model_by_alias=True,
    summary="Ver el perfil publico de un artista",
)
def get_user_profile(
    username: str,
    db: Session = Depends(get_db),
) -> PublicUserResponse:
    return user_controller.get_user_profile(db, username)

@router.get(
    "/{username}/portfolios",
    response_model=list[PortfolioSummaryResponse],
    summary="Los portafolios de un perfil",
)
def portafolios_de(
    username: str,
    viewer: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> list[PortfolioSummaryResponse]:
    return portfolio_controller.list_portfolios(db, username, viewer)
