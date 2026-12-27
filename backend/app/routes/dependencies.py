"""Reusable authentication dependency."""
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.database import Database

from app.database.sync import get_db
from app.services import auth, users

bearer = HTTPBearer(auto_error=False)
Db = Annotated[Database, Depends(get_db)]
Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]


def _unauthorized() -> HTTPException:
    return HTTPException(401, "Invalid or missing token", {"WWW-Authenticate": "Bearer"})


def current_user(credentials: Credentials, db: Db) -> dict:
    if credentials is None:
        raise _unauthorized()
    user_id = auth.user_id_for_token(db, credentials.credentials)
    user = users.get_user(db, user_id) if user_id else None
    if user is None:
        raise _unauthorized()
    return user


CurrentUser = Annotated[dict, Depends(current_user)]
