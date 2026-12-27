"""Token creation, hashing, lookup and revocation."""
import hashlib
import secrets
from datetime import datetime, timezone

from pymongo.database import Database


def hash_token(token: str) -> str:
    # SHA-256 is enough for 256-bit random tokens (unlike human passwords).
    return hashlib.sha256(token.encode()).hexdigest()


def issue_token(db: Database, user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    db["auth_tokens"].insert_one({
        "_id": hash_token(token),
        "user_id": user_id,
        "created_at": datetime.now(timezone.utc),
        "revoked_at": None,
    })
    return token


def user_id_for_token(db: Database, token: str) -> str | None:
    record = db["auth_tokens"].find_one({"_id": hash_token(token), "revoked_at": None})
    return record["user_id"] if record else None


def revoke_token(db: Database, token: str) -> None:
    db["auth_tokens"].update_one(
        {"_id": hash_token(token)}, {"$set": {"revoked_at": datetime.now(timezone.utc)}}
    )
