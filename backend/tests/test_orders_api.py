import asyncio

from test_app_mcp import http_client, new_token, real_app, seed  # noqa: F401


def test_confirm_flow_and_web_page(real_app):  # noqa: F811
    async def scenario():
        async with real_app.router.lifespan_context(real_app):
            seed()
            async with http_client(real_app) as http:
                assert "Twiggy Genie" in (await http.get("/app/")).text
                assert (await http.get("/api/cart")).status_code == 401
                http.headers["Authorization"] = f"Bearer {await new_token(http)}"
                assert (await http.post("/api/orders/preview", json={})).status_code == 409
                from app.database.mongodb import mongodb
                from app.services.commerce import cart
                user = mongodb.database.users.find_one()
                cart.add_to_cart(mongodb.database, user, "D0001", 1)
                preview = (await http.post("/api/orders/preview", json={})).json()
                body = {"confirmation_id": preview["confirmation_id"]}
                order = (await http.post("/api/orders/place", json=body)).json()
                assert (await http.get("/api/orders")).json()[0]["order_id"] == order["order_id"]
                url = f"/api/orders/{order['order_id']}/cancel"
                assert (await http.post(url)).json()["status"] == "CANCELLED"

    asyncio.run(scenario())
