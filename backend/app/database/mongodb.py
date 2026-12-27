"""One MongoDB client per API process, shared by health checks and app data."""
import asyncio
import logging
import threading

from pymongo import ASCENDING, MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.config import Settings

logger = logging.getLogger(__name__)


class DatabaseUnavailable(Exception):
    pass


def ensure_indexes(db: Database) -> None:
    # users._id and auth_tokens._id (the token hash) are unique automatically.
    db["auth_tokens"].create_index([("user_id", ASCENDING)])
    # One order per cart revision and per confirmation: blocks duplicates.
    db["orders"].create_index([("cart_revision", ASCENDING)], unique=True)
    db["orders"].create_index([("confirmation_id", ASCENDING)], unique=True)
    db["orders"].create_index([("user_id", ASCENDING), ("placed_at", ASCENDING)])
    # Old previews are removed a day after they expire.
    db["order_previews"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=86400)


class MongoDB:
    def __init__(self) -> None:
        self.client: MongoClient | None = None
        self.database: Database | None = None
        self._initialized = False
        self._lock = threading.RLock()

    def _open(self, settings: Settings) -> None:
        with self._lock:
            if self.client is not None:
                return
            uri = settings.mongodb_uri.get_secret_value()
            if not uri:
                logger.warning("MONGODB_URI is not set; database is disabled")
                raise DatabaseUnavailable
            try:
                client = MongoClient(uri, serverSelectionTimeoutMS=5000, tz_aware=True)
            except (PyMongoError, ValueError) as exc:
                # Log the type only: messages can contain parts of the URI.
                logger.error("Invalid MongoDB configuration (%s)", type(exc).__name__)
                raise DatabaseUnavailable from None
            self.client = client
            self.database = client[settings.database_name]

    def _initialize(self) -> None:
        """Create the database and indexes. Safe to repeat."""
        with self._lock:
            if self._initialized:
                return
            self.database["app_metadata"].update_one(
                {"_id": "schema"}, {"$setOnInsert": {"version": 1}}, upsert=True
            )
            ensure_indexes(self.database)
            self._initialized = True

    def get_database(self, settings: Settings) -> Database:
        self._open(settings)
        self._initialize()
        return self.database

    def _check(self) -> bool:
        if self.client is None:
            return False
        try:
            self.client.admin.command("ping")
            self._initialize()
            return True
        except PyMongoError as exc:
            logger.error("MongoDB check failed (%s)", type(exc).__name__)
            return False

    async def connect(self, settings: Settings) -> None:
        try:
            await asyncio.to_thread(self._open, settings)
        except DatabaseUnavailable:
            return
        if await self.ping():
            logger.info("Connected to database '%s'", settings.database_name)

    async def ping(self) -> bool:
        # PyMongo blocks, so run it off the event loop.
        return await asyncio.to_thread(self._check)

    async def close(self) -> None:
        with self._lock:
            client, self.client, self.database = self.client, None, None
            self._initialized = False
        if client is not None:
            await asyncio.to_thread(client.close)
            logger.info("MongoDB connection closed")


mongodb = MongoDB()
