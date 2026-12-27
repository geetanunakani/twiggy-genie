"""Diet and allergen rules. Request filters can only tighten the saved profile."""
from app.services.commerce.errors import CommerceError

DIET_RULES = {
    "veg": {"veg_type": "veg"},
    "jain": {"veg_type": "veg", "jain_friendly": True},
    "eggetarian": {"veg_type": {"$in": ["veg", "egg"]}},
    "nonveg": {},
}


def safe_filter(user: dict, diet: str | None = None, exclude_allergens: list | None = None) -> dict:
    """MongoDB filter matching only dishes allowed for this user."""
    blocked = sorted(set(user["allergens"]) | set(exclude_allergens or []))
    rules = [DIET_RULES[user["diet"]]]
    if diet:
        rules.append(DIET_RULES[diet])
    # The allergen list must exist: a missing list never means "safe".
    rules.append({"allergens": {"$type": "array", "$nin": blocked}})
    return {"$and": rules}


def check_dish(db, user: dict, dish_id: str) -> dict:
    """Return the dish if this user may order it now, otherwise raise."""
    dish = db["dishes"].find_one({"_id": dish_id})
    if dish is None:
        raise CommerceError("DISH_NOT_FOUND", "No dish has that id")
    if db["dishes"].find_one({"$and": [{"_id": dish_id}, safe_filter(user)]}) is None:
        raise CommerceError("DIETARY_RESTRICTION",
                            "This dish conflicts with your diet or allergen settings")
    restaurant = db["restaurants"].find_one({"_id": dish["restaurant_id"]})
    if restaurant is None or restaurant.get("is_open") is not True:
        raise CommerceError("RESTAURANT_CLOSED", "This restaurant is not taking orders")
    return dish
