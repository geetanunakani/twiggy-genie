"""Preview, place, track and cancel. Order status is simulated from elapsed time."""
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from pymongo.errors import DuplicateKeyError

from app.services.commerce.cart import price_lines
from app.services.commerce.errors import CommerceError
from app.services.commerce.safety import check_dish

PREVIEW_TTL = timedelta(minutes=10)
HIGH_VALUE = 2000  # above this, a second explicit confirmation is required
ACCEPTED_AFTER = timedelta(minutes=2)
PREPARING_AFTER = timedelta(minutes=5)  # cancellation closes here
DELIVERY_TIME = timedelta(minutes=15)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def preview_order(db, user, delivery_address: str | None = None) -> dict:
    cart = db["carts"].find_one({"_id": user["_id"]})
    if cart is None or not cart["items"]:
        raise CommerceError("CART_EMPTY", "Add a dish before previewing")
    for item in cart["items"]:
        check_dish(db, user, item["dish_id"])
    lines, total = price_lines(db, cart["items"])
    address = delivery_address or user.get("address")
    preview = {
        "_id": secrets.token_urlsafe(16),
        "user_id": user["_id"],
        "cart_revision": cart["revision"],
        "restaurant_id": cart["restaurant_id"],
        "items": lines,
        "total": total,
        "delivery_address": address,
        "expires_at": _now() + PREVIEW_TTL,
    }
    db["order_previews"].insert_one(preview)

    warnings = []
    if not address:
        warnings.append("No delivery address is set")
    if user.get("budget") and total > user["budget"]:
        warnings.append("Total is above your saved budget")
    return {
        "confirmation_id": preview["_id"],
        "expires_at": preview["expires_at"].isoformat(),
        "restaurant_id": cart["restaurant_id"],
        "items": lines,
        "total": total,
        "currency": "INR",
        "prep_minutes": max(line["prep_minutes"] for line in lines),  # excludes travel
        "delivery_address": address,
        "requires_high_value_confirmation": total > HIGH_VALUE,
        "warnings": warnings,
        "next_step": "Show this to the user. Call place_order only after they say yes.",
    }


def _status(order: dict) -> str:
    if order["cancelled_at"]:
        return "CANCELLED"
    age = _now() - order["placed_at"]
    cooked = PREPARING_AFTER + timedelta(minutes=order["prep_minutes"])
    if age < ACCEPTED_AFTER:
        return "PLACED"
    if age < PREPARING_AFTER:
        return "ACCEPTED"
    if age < cooked:
        return "PREPARING"
    return "OUT_FOR_DELIVERY" if age < cooked + DELIVERY_TIME else "DELIVERED"


def _public(order: dict) -> dict:
    status = _status(order)
    return {"order_id": order["_id"], "status": status,
            "cancellable": status in ("PLACED", "ACCEPTED"),
            "restaurant_id": order["restaurant_id"], "items": order["items"],
            "total": order["total"], "currency": "INR",
            "delivery_address": order["delivery_address"],
            "placed_at": order["placed_at"].isoformat()}


def _clear_cart(db, order: dict) -> None:
    # Only removes the exact cart that was ordered, never newer changes.
    db["carts"].delete_one({"_id": order["user_id"], "revision": order["cart_revision"]})


def _already_placed(db, order: dict) -> dict:
    _clear_cart(db, order)
    return {**_public(order), "already_placed": True}


def place_order(db, user, confirmation_id: str, confirm_high_value: bool = False) -> dict:
    preview = db["order_previews"].find_one({"_id": confirmation_id, "user_id": user["_id"]})
    if preview is None:
        raise CommerceError("CONFIRMATION_NOT_FOUND", "Unknown confirmation id")
    # A retry, or a second preview of the same cart, returns the first order.
    existing = db["orders"].find_one({"cart_revision": preview["cart_revision"]})
    if existing:
        return _already_placed(db, existing)
    if preview["expires_at"] <= _now():
        raise CommerceError("CONFIRMATION_EXPIRED", "Preview the order again")

    cart = db["carts"].find_one({"_id": user["_id"]})
    if cart is None or cart["revision"] != preview["cart_revision"]:
        raise CommerceError("CART_CHANGED", "The cart changed. Preview the order again")
    for item in cart["items"]:
        check_dish(db, user, item["dish_id"])
    lines, total = price_lines(db, cart["items"])
    before = [(i["dish_id"], i["unit_price"]) for i in preview["items"]]
    if before != [(i["dish_id"], i["unit_price"]) for i in lines]:
        raise CommerceError("PRICE_CHANGED", "Prices changed. Preview the order again")
    if total > HIGH_VALUE and not confirm_high_value:
        raise CommerceError("HIGH_VALUE_CONFIRMATION_REQUIRED",
                            f"Total is Rs {total}. Ask the user again, then set "
                            "confirm_high_value to true")

    order = {
        "_id": uuid.uuid4().hex,
        "user_id": user["_id"],
        "confirmation_id": confirmation_id,
        "cart_revision": preview["cart_revision"],
        "restaurant_id": preview["restaurant_id"],
        "items": lines,
        "total": total,
        "prep_minutes": max(line["prep_minutes"] for line in lines),
        "delivery_address": preview["delivery_address"],
        "placed_at": _now(),
        "cancelled_at": None,
    }
    try:
        db["orders"].insert_one(order)  # unique indexes stop duplicate orders
    except DuplicateKeyError:
        return _already_placed(db, db["orders"].find_one(
            {"cart_revision": preview["cart_revision"]}))
    _clear_cart(db, order)
    return {**_public(order), "already_placed": False}


def _own_order(db, user, order_id: str) -> dict:
    # Another user's order looks exactly like a missing one.
    order = db["orders"].find_one({"_id": order_id, "user_id": user["_id"]})
    if order is None:
        raise CommerceError("ORDER_NOT_FOUND", "No order of yours has that id")
    return order


def track_order(db, user, order_id: str) -> dict:
    return _public(_own_order(db, user, order_id))


def cancel_order(db, user, order_id: str) -> dict:
    _own_order(db, user, order_id)
    # One atomic update: ownership, not cancelled, and still inside the window.
    changed = db["orders"].update_one(
        {"_id": order_id, "user_id": user["_id"], "cancelled_at": None,
         "placed_at": {"$gt": _now() - PREPARING_AFTER}},
        {"$set": {"cancelled_at": _now()}},
    )
    order = _own_order(db, user, order_id)
    if changed.modified_count == 0:
        if order["cancelled_at"]:
            raise CommerceError("ALREADY_CANCELLED", "This order is already cancelled")
        raise CommerceError("NOT_CANCELLABLE", f"Order is {_status(order)}")
    return _public(order)
