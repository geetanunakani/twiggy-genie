import json
import os
import uuid
from pathlib import Path

import pytest
from pymongo import MongoClient
from pymongo.uri_parser import parse_uri

from app.models.dataset import DishRecord, RestaurantRecord
from app.services.ingestion import pipeline
from app.services.ingestion.validator import validate

DATA = Path(__file__).resolve().parents[1] / "data"
RESTAURANT = {"id": "R001", "name": "A", "city": "Pune", "cuisine": "Chinese",
              "description": "d", "lat": 18.5, "lng": 73.8, "rating": 4.0,
              "open_hours": "18:00-02:00", "is_open": True, "price_band": 2}
DISH = {"id": "D0001", "restaurant_id": "R001", "name": "Rice", "veg_type": "veg",
        "jain_friendly": False, "spice_level": 0, "allergens": [], "price": 100,
        "prep_minutes": 10, "rating": 4.0}


def test_valid_records_and_cleaning():
    dish = {**DISH, "name": "  Veg   Rice ", "veg_type": "VEG", "allergens": ["Soy", "dairy", "soy"]}
    record = validate([dish], DishRecord, {"R001"}).valid[0]
    assert (record.name, record.veg_type, record.allergens) == ("Veg Rice", "veg", ["dairy", "soy"])
    assert validate([RESTAURANT], RestaurantRecord).valid


@pytest.mark.parametrize("change", [
    {"price": "100"}, {"price": -1}, {"allergens": ["fishh"]}, {"allergens": None},
    {"jain_friendly": True, "veg_type": "nonveg"}, {"veg_type": "egg"},
    {"restaurant_id": "R999"}, {"extra": 1}, {"name": "   "},
])
def test_invalid_dishes(change):
    result = validate([{**DISH, **change}], DishRecord, {"R001"})
    assert not result.valid and len(result.invalid) == 1


def test_missing_field_and_non_object():
    missing = {k: v for k, v in DISH.items() if k != "allergens"}
    assert len(validate([missing, "junk", None], DishRecord, {"R001"}).invalid) == 3


def test_duplicates():
    same = validate([DISH, dict(DISH)], DishRecord, {"R001"})
    assert (len(same.valid), len(same.skipped)) == (1, 1)
    conflict = validate([DISH, {**DISH, "price": 200}], DishRecord, {"R001"})
    assert (len(conflict.valid), len(conflict.invalid)) == (0, 2)


def test_real_dataset_dry_run():
    report = pipeline.run(DATA, None)
    assert report["restaurants"]["valid"] == 120
    assert report["dishes"]["valid"] == 3000
    assert len(report["flagged_descriptions"]) == 8


@pytest.fixture
def test_db():
    """Throwaway database on a LOCAL server only; never Atlas."""
    uri = os.getenv("TEST_MONGODB_URI")
    if not uri:
        pytest.skip("set TEST_MONGODB_URI to a local MongoDB to run")
    assert all(h in ("localhost", "127.0.0.1") for h, _ in parse_uri(uri)["nodelist"])
    name = f"tg_test_{uuid.uuid4().hex[:8]}"
    with MongoClient(uri) as client:
        yield client[name]
        client.drop_database(name)


def test_repeated_ingestion(test_db, tmp_path):
    def write(price):
        (tmp_path / "restaurants.json").write_text(json.dumps([RESTAURANT]))
        (tmp_path / "dishes.json").write_text(json.dumps([{**DISH, "price": price}]))
        return pipeline.run(tmp_path, test_db)["dishes"]

    assert write(100)["inserted"] == 1
    again = write(100)
    assert (again["inserted"], again["updated"], again["unchanged"]) == (0, 0, 1)
    assert write(150)["updated"] == 1
    assert test_db.dishes.count_documents({}) == 1
    assert test_db.dishes.find_one()["price"] == 150


def test_real_dataset_twice(test_db):
    pipeline.run(DATA, test_db)
    second = pipeline.run(DATA, test_db)
    assert second["dishes"]["unchanged"] == 3000 and second["dishes"]["inserted"] == 0
    assert test_db.restaurants.count_documents({}) == 120
