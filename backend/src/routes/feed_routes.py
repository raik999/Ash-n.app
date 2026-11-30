from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from config.database import get_db
from controller import feed_controller
from entities.user import User
from middleware.auth_middleware import get_current_user
from services.feed_service import TAMANO_PAGINA
from validations.feed_validation import FeedResponse, InteresResponse, TagFeedResponse

router = APIRouter(prefix="/api/feed", tags=["Inicio"])

@router.get(
    "",
    response_model=FeedResponse,
    summary="Siguiente pagina de la pantalla de inicio",
)
def home(
    limit: int = Query(default=TAMANO_PAGINA, ge=1, le=30),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FeedResponse:
    return feed_controller.home(db, current_user, limit)

@router.get(
    "/intereses",
    response_model=list[InteresResponse],
    summary="Mis # con puntos de popularidad",
)
def intereses(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[InteresResponse]:
    return feed_controller.intereses(db, current_user)

@router.get(
    "/tags/{tag_id}",
    response_model=TagFeedResponse,
    summary="Siguiente pagina de la pantalla de un #",
)
def por_tag(
    tag_id: int,
    limit: int = Query(default=TAMANO_PAGINA, ge=1, le=30),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TagFeedResponse:
    return feed_controller.por_tag(db, current_user, tag_id, limit)
