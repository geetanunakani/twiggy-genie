from fastapi import APIRouter, Response

from app.models.user import TokenRequest, TokenResponse
from app.routes.dependencies import Credentials, CurrentUser, Db
from app.services import auth, users

router = APIRouter(tags=["auth"])


@router.post("/api/eval/token", response_model=TokenResponse, status_code=201)
def create_eval_token(data: TokenRequest, db: Db, response: Response):
    user = users.create_user(db, data)
    token = auth.issue_token(db, user["_id"])
    response.headers["Cache-Control"] = "no-store"
    return TokenResponse(token=token, user_id=user["_id"], user=users.to_profile(user))


@router.post("/api/me/logout", status_code=204)
def logout(user: CurrentUser, credentials: Credentials, db: Db):
    auth.revoke_token(db, credentials.credentials)
