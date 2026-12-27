"""One cart per user (_id = user id). Each change gets a new random revision."""
import uuid
from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from app.services.commerce.errors import CommerceError
from app.services.commerce.safety import check_dish

MAX_QUANTITY = 20


def add_to_cart(db, user, dish_id: str, quantity: int, replace_cart: bool = False) -> dict:
    dish = check_dish(db, user, dish_id)
    for _ in range(3):  # retry if another request changed the cart in between
        cart = db["carts"].find_one({"_id": user["_id"]})
        items = {} if cart is None or replace_cart else {
            i["dish_id"]: i["quantity"] for i in cart["items"]}
        if items and cart["restaurant_id"] != dish["restaurant_id"]:
            raise CommerceError("RESTAURANT_MISMATCH",
                                "The cart has another restaurant's dishes. Set replace_cart "
                                "to true only if the user agrees to empty it.")
        items[dish_id] = items.get(dish_id, 0) + quantity
        if items[dish_id] > MAX_QUANTITY:
            raise CommerceError("QUANTITY_LIMIT", f"At most {MAX_QUANTITY} of one dish")
        fields = {
            "restaurant_id": dish["restaurant_id"],
            "items": [{"dish_id": k, "quantity": v} for k, v in items.items()],
            "revision": uuid.uuid4().hex,
            "updated_at": datetime.now(timezone.utc),
        }
        if cart is None:
            try:
                db["carts"].insert_one({"_id": user["_id"], **fields})
            except DuplicateKeyError:
                continue
        else:
            changed = db["carts"].update_one(
                {"_id": user["_id"], "revision": cart["revision"]}, {"$set": fields})
            if changed.matched_count == 0:
                continue
        return view_cart(db, user)
    raise CommerceError("CART_BUSY", "The cart changed at the same time. Try again.")


def price_lines(db, items: list) -> tuple[list, int]:
    """Prices always come from the database, never from the caller."""
    lines = []
    for item in items:
        dish = db["dishes"].find_one({"_id": item["dish_id"]})
        if dish is None:
            raise CommerceError("CART_CHANGED", "A dish in the cart is no longer available")
        lines.append({"dish_id": dish["_id"], "name": dish["name"], "quantity": item["quantity"],
                      "unit_price": dish["price"], "line_total": dish["price"] * item["quantity"],
                      "prep_minutes": dish["prep_minutes"]})
    return lines, sum(line["line_total"] for line in lines)


def view_cart(db, user) -> dict:
    cart = db["carts"].find_one({"_id": user["_id"]})
    if cart is None:
        return {"restaurant_id": None, "items": [], "total": 0, "currency": "INR"}
    lines, total = price_lines(db, cart["items"])
    return {"restaurant_id": cart["restaurant_id"], "items": lines, "total": total,
            "currency": "INR"}
