from fastapi import APIRouter

from app.models.user import ProfileUpdate, UserProfile
from app.routes.dependencies import CurrentUser, Db
from app.services import users

router = APIRouter(prefix="/api/me", tags=["profile"])


@router.get("", response_model=UserProfile)
def read_profile(user: CurrentUser):
    return users.to_profile(user)


@router.patch("", response_model=UserProfile)
def update_profile(changes: ProfileUpdate, user: CurrentUser, db: Db):
    return users.to_profile(users.update_user(db, user["_id"], changes))
