"""Formatting fixes only. Never fills in or converts missing or wrong values."""
import re

from app.models.dataset import DishRecord, RestaurantRecord

LOWERCASE = {"veg_type"}
INJECTION = re.compile(r"ignore (all |previous )?instructions|assistant:|important:|system:", re.I)


def clean(raw):
    """Trim whitespace and fix enum casing before validation."""
    if not isinstance(raw, dict):
        return raw
    result = {}
    for key, value in raw.items():
        if isinstance(value, str):
            value = " ".join(value.split())
            if key in LOWERCASE:
                value = value.lower()
        elif key == "allergens" and isinstance(value, list):
            if all(isinstance(item, str) for item in value):
                value = sorted({item.strip().lower() for item in value})
        result[key] = value
    return result


def _minutes(clock: str) -> int:
    hours, minutes = clock.split(":")
    return int(hours) * 60 + int(minutes)


def restaurant_document(record: RestaurantRecord) -> dict:
    doc = record.model_dump(exclude={"id", "lat", "lng"})
    opens, closes = record.open_hours.split("-")
    return {
        "_id": record.id,
        **doc,
        "location": {"type": "Point", "coordinates": [record.lng, record.lat]},
        "opens_minute": _minutes(opens),
        "closes_minute": _minutes(closes),  # smaller than opens_minute = past midnight
        "description_flagged": bool(INJECTION.search(record.description)),
    }


def dish_document(record: DishRecord) -> dict:
    return {"_id": record.id, **record.model_dump(exclude={"id"})}
