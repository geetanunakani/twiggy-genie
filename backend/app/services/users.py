import uuid
from datetime import datetime, timezone

from pymongo import ReturnDocument
from pymongo.database import Database

from app.models.user import ProfileUpdate, TokenRequest, UserProfile


def to_profile(doc: dict) -> UserProfile:
    # Only fields declared on UserProfile leave the server.
    return UserProfile(user_id=doc["_id"], **{k: v for k, v in doc.items() if k != "_id"})


def create_user(db: Database, data: TokenRequest) -> dict:
    now = datetime.now(timezone.utc)
    now = now.replace(microsecond=now.microsecond // 1000 * 1000)  # BSON precision
    doc = {"_id": str(uuid.uuid4()), **data.model_dump(), "created_at": now, "updated_at": now}
    db["users"].insert_one(doc)
    return doc


def get_user(db: Database, user_id: str) -> dict | None:
    return db["users"].find_one({"_id": user_id})


def update_user(db: Database, user_id: str, changes: ProfileUpdate) -> dict | None:
    fields = changes.model_dump(exclude_unset=True)
    fields["updated_at"] = datetime.now(timezone.utc)
    return db["users"].find_one_and_update(
        {"_id": user_id}, {"$set": fields}, return_document=ReturnDocument.AFTER
    )
