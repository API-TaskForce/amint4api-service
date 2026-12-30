"""Public profile of a user."""

from fastapi import APIRouter
from sqlalchemy import func, select

from ..db import Db
from ..errors import NotFound, responses
from ..models import Collection, Datasheet, User
from ..visibility import is_public
from . import service
from .schemas import Profile

router = APIRouter(tags=["Profiles"])


@router.get("/users/{username}", operation_id="getProfile", summary="Public profile", responses=responses(404, 422))
def get_profile(username: str, db: Db) -> Profile:
    """Its Datasheets and collections are in their lists, with `owner`."""
    user = db.scalar(select(User).where(service.by_username(username), User.active))
    if user is None:
        raise NotFound

    def count(table) -> int:
        return db.scalar(select(func.count()).select_from(table).where(table.owner_id == user.id, is_public(table)))

    return Profile(
        username=user.username,
        public_datasheets=count(Datasheet),
        public_collections=count(Collection),
        created_at=user.created_at,
    )
