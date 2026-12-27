"""Database dependency for synchronous route handlers."""
from pymongo.database import Database

from app.config import get_settings
from app.database.mongodb import DatabaseUnavailable, ensure_indexes, mongodb

__all__ = ["DatabaseUnavailable", "ensure_indexes", "get_db"]


def get_db() -> Database:
    return mongodb.get_database(get_settings())
