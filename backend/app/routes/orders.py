"""Cart and order REST API for the web app. place() runs only from the Confirm button."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.routes.dependencies import CurrentUser, Db
from app.services.commerce import cart, orders
from app.services.commerce.errors import CommerceError

router = APIRouter(prefix="/api", tags=["orders"])


class Preview(BaseModel):
    delivery_address: str | None = Field(None, min_length=5, max_length=300)


class Place(BaseModel):
    confirmation_id: str = Field(min_length=1, max_length=64)
    confirm_high_value: bool = False


def run(action, *args):
    try:
        return action(*args)
    except CommerceError as exc:
        raise HTTPException(409, exc.message)


@router.get("/cart")
def view(user: CurrentUser, db: Db):
    return run(cart.view_cart, db, user)


@router.post("/orders/preview")
def preview(body: Preview, user: CurrentUser, db: Db):
    return run(orders.preview_order, db, user, body.delivery_address)


@router.post("/orders/place")
def place(body: Place, user: CurrentUser, db: Db):
    return run(orders.place_order, db, user, body.confirmation_id, body.confirm_high_value)


@router.get("/orders")
def history(user: CurrentUser, db: Db):
    found = db["orders"].find({"user_id": user["_id"]}).sort("placed_at", -1).limit(10)
    return [orders.track_order(db, user, o["_id"]) for o in found]


@router.post("/orders/{order_id}/cancel")
def cancel(order_id: str, user: CurrentUser, db: Db):
    return run(orders.cancel_order, db, user, order_id)
