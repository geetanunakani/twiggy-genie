from pathlib import Path

from pymongo.database import Database

from app.models.dataset import DishRecord, RestaurantRecord
from app.services.ingestion import loader, normalizer
from app.services.ingestion.parser import read_records
from app.services.ingestion.validator import validate


def run(data_dir: Path, db: Database | None) -> dict:
    """Ingest both files. With db=None, only parse and validate (dry run)."""
    restaurant_rows = read_records(data_dir / "restaurants.json")
    dish_rows = read_records(data_dir / "dishes.json")

    restaurants = validate(restaurant_rows, RestaurantRecord)
    dishes = validate(dish_rows, DishRecord, {r.id for r in restaurants.valid})
    documents = {
        "restaurants": [normalizer.restaurant_document(r) for r in restaurants.valid],
        "dishes": [normalizer.dish_document(d) for d in dishes.valid],
    }

    report = {
        name: {"read": len(rows), "valid": len(res.valid),
               "invalid": res.invalid, "skipped": res.skipped}
        for name, rows, res in (("restaurants", restaurant_rows, restaurants),
                                ("dishes", dish_rows, dishes))
    }
    report["flagged_descriptions"] = [
        d["_id"] for d in documents["restaurants"] if d["description_flagged"]
    ]
    if db is not None:
        loader.ensure_indexes(db)
        for name, docs in documents.items():  # restaurants first
            report[name].update(loader.upsert(db, name, docs))
    return report
