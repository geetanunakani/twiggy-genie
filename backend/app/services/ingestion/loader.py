"""Synchronous PyMongo writes. Upserts keyed on _id make reruns safe."""
from pymongo import ASCENDING, GEOSPHERE, TEXT, ReplaceOne
from pymongo.database import Database

INDEXES = {
    "restaurants": [
        [("city", ASCENDING), ("is_open", ASCENDING), ("cuisine", ASCENDING)],
        [("location", GEOSPHERE)],
    ],
    "dishes": [
        [("restaurant_id", ASCENDING), ("veg_type", ASCENDING), ("price", ASCENDING)],
        [("veg_type", ASCENDING), ("price", ASCENDING)],
        [("jain_friendly", ASCENDING), ("price", ASCENDING)],
        [("name", TEXT)],
    ],
}


def ensure_indexes(db: Database) -> None:
    for collection, indexes in INDEXES.items():
        for keys in indexes:
            db[collection].create_index(keys)  # no-op if it already exists


def upsert(db: Database, collection: str, documents: list[dict]) -> dict:
    counts = {"inserted": 0, "updated": 0, "unchanged": 0}
    if documents:
        result = db[collection].bulk_write(
            [ReplaceOne({"_id": d["_id"]}, d, upsert=True) for d in documents],
            ordered=False,
        )
        counts = {
            "inserted": result.upserted_count,
            "updated": result.modified_count,
            "unchanged": result.matched_count - result.modified_count,
        }
    # Reported, never deleted automatically.
    ids = [d["_id"] for d in documents]
    counts["in_db_but_not_in_this_run"] = db[collection].count_documents({"_id": {"$nin": ids}})
    return counts
