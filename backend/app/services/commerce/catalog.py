"""Restaurant search and menus. Descriptions are never returned: they are untrusted."""
import re

from app.models.user import KNOWN_CITIES
from app.services.commerce.errors import CommerceError
from app.services.commerce.safety import safe_filter

ALLERGEN_NOTE = "Based only on listed allergens. Ask the restaurant about cross-contamination."


def _public_restaurant(doc: dict) -> dict:
    return {"restaurant_id": doc["_id"], **{k: doc.get(k) for k in (
        "name", "city", "cuisine", "rating", "price_band", "open_hours", "is_open")}}


def _public_dish(doc: dict) -> dict:
    return {"dish_id": doc["_id"], **{k: doc.get(k) for k in (
        "restaurant_id", "name", "veg_type", "jain_friendly", "spice_level",
        "allergens", "price", "prep_minutes", "rating")}}


def _dish_filter(user, diet, exclude_allergens, max_price, dish_name, min_spice) -> dict:
    query = safe_filter(user, diet, exclude_allergens)
    if max_price is not None:
        query["$and"].append({"price": {"$lte": max_price}})
    if min_spice is not None:
        query["$and"].append({"spice_level": {"$gte": min_spice}})
    if dish_name:
        query["$and"].append({"name": {"$regex": re.escape(dish_name), "$options": "i"}})
    return query


def search_restaurants(db, user, city=None, cuisine=None, diet=None, exclude_allergens=None,
                       dish_name=None, max_price=None, include_closed=False, limit=10) -> dict:
    city = " ".join((city or user["city"]).split())
    city = KNOWN_CITIES.get(city.lower(), city)
    query = {"city": city}
    if cuisine:
        query["cuisine"] = {"$regex": f"^{re.escape(cuisine.strip())}$", "$options": "i"}
    if not include_closed:
        query["is_open"] = True

    found = list(db["restaurants"].find(query))
    dishes = _dish_filter(user, diet, exclude_allergens, max_price, dish_name, None)
    dishes["$and"].append({"restaurant_id": {"$in": [r["_id"] for r in found]}})
    # Keep only restaurants that have at least one dish this user can eat.
    usable = set(db["dishes"].distinct("restaurant_id", dishes))
    matches = sorted((r for r in found if r["_id"] in usable),
                     key=lambda r: (-r["rating"], r["_id"]))
    return {"city": city, "total_matches": len(matches),
            "restaurants": [_public_restaurant(r) for r in matches[:limit]]}


def get_menu(db, user, restaurant_id, diet=None, exclude_allergens=None, dish_name=None,
             max_price=None, min_spice=None, limit=25) -> dict:
    restaurant = db["restaurants"].find_one({"_id": restaurant_id})
    if restaurant is None:
        raise CommerceError("RESTAURANT_NOT_FOUND", "No restaurant has that id")
    query = _dish_filter(user, diet, exclude_allergens, max_price, dish_name, min_spice)
    query["$and"].append({"restaurant_id": restaurant_id})
    dishes = sorted(db["dishes"].find(query), key=lambda d: d["_id"])
    return {"restaurant": _public_restaurant(restaurant), "total_matches": len(dishes),
            "dishes": [_public_dish(d) for d in dishes[:limit]], "allergen_note": ALLERGEN_NOTE}
