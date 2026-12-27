"""/mcp through the real FastAPI app and its lifespan, using the official MCP client.

No remote network (the TCP test stays on 127.0.0.1) and no Atlas: settings are replaced (.env is never read) and the real
connection class is given an in-memory MongoDB.
"""
import asyncio
import contextlib
import os
import socket

import httpx
import mongomock
import pytest
import uvicorn
from mcp.client import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import MCPError

import app.database.mongodb as mongodb_module
import app.database.sync as sync_module
import app.main as main_module
import mcp_server.server as server_module
from app.config import Settings

BASE = "http://127.0.0.1:8000"
TOOLS = ["search_restaurants", "get_menu", "add_to_cart", "view_cart",
         "preview_order", "place_order", "track_order", "cancel_order"]
TOKEN_BODY = {"diet": "veg", "allergens": ["peanuts"], "city": "Pune", "budget": 500}


class MemoryClient(mongomock.MongoClient):
    def __init__(self, *args, **kwargs):
        super().__init__(tz_aware=True)

    @property
    def admin(self):
        return type("Admin", (), {"command": lambda self, name: {"ok": 1}})()


@pytest.fixture
def real_app(monkeypatch):
    settings = Settings(mongodb_uri="mongodb://test.invalid")
    for module in (main_module, sync_module, server_module):
        monkeypatch.setattr(module, "get_settings", lambda: settings)
    monkeypatch.setattr(mongodb_module, "MongoClient", MemoryClient)
    assert mongodb_module.mongodb.client is None  # no real connection is open
    return main_module.app


def seed():
    db = mongodb_module.mongodb.database
    db.restaurants.insert_one({
        "_id": "R001", "name": "Cafe", "city": "Pune", "cuisine": "Chinese", "rating": 4.0,
        "price_band": 2, "open_hours": "10:00-23:00", "is_open": True})
    db.dishes.insert_one({
        "_id": "D0001", "restaurant_id": "R001", "name": "Rice", "veg_type": "veg",
        "jain_friendly": False, "spice_level": 1, "allergens": [], "price": 100,
        "prep_minutes": 10, "rating": 4.0})


def http_client(app, token=None, base=BASE):
    """In-process client for app, or a real TCP client when app is None."""
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    transport = httpx.ASGITransport(app=app) if app else None
    return httpx.AsyncClient(transport=transport, base_url=base, headers=headers,
                              trust_env=False)


@contextlib.asynccontextmanager
async def running(app, mode):
    """Start the app; yield (app for http_client, base URL)."""
    if mode == "asgi":
        async with app.router.lifespan_context(app):
            yield app, BASE
        return
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0,
                                           log_level="warning", lifespan="on"))
    task = asyncio.create_task(server.serve())
    try:
        while not server.started:
            assert not task.done(), "server failed to start"
            await asyncio.sleep(0.01)
        port = server.servers[0].sockets[0].getsockname()[1]
        yield None, f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        await task


async def new_token(http):
    response = await http.post("/api/eval/token", json=TOKEN_BODY)
    assert response.status_code == 201
    return response.json()["token"]


@pytest.mark.parametrize("mode", ["asgi", "tcp"])
def test_all_tools_through_the_real_app(real_app, mode):
    async def scenario():
        async with running(real_app, mode) as (app, base):
            seed()
            async with http_client(app, base=base) as http:
                token = await new_token(http)
            async with http_client(app, token, base) as http:
                transport = streamable_http_client(f"{base}/mcp", http_client=http)
                async with Client(transport) as client:
                    listed = (await client.list_tools()).tools
                    assert sorted(t.name for t in listed) == sorted(TOOLS)
                    used = []

                    async def call(name, **arguments):
                        used.append(name)
                        result = (await client.call_tool(name, arguments)).structured_content
                        assert result["ok"], (name, result)
                        return result["data"]

                    assert (await call("search_restaurants"))["total_matches"] == 1
                    assert (await call("get_menu", restaurant_id="R001"))["total_matches"] == 1
                    await call("add_to_cart", dish_id="D0001", quantity=2)
                    assert (await call("view_cart"))["total"] == 200
                    preview = await call("preview_order", delivery_address="12 MG Road")
                    order = await call("place_order",
                                       confirmation_id=preview["confirmation_id"])
                    tracked = await call("track_order", order_id=order["order_id"])
                    assert tracked["status"] == "PLACED"
                    cancelled = await call("cancel_order", order_id=order["order_id"])
                    assert cancelled["status"] == "CANCELLED"
                    assert used == TOOLS

    asyncio.run(scenario())
    assert mongodb_module.mongodb.client is None  # lifespan closed it


def test_tokens_and_exact_path(real_app):
    rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    accept = {"accept": "application/json, text/event-stream"}

    async def scenario():
        async with real_app.router.lifespan_context(real_app):
            async with http_client(real_app) as http:
                async def post(path, token=None):
                    extra = {"Authorization": f"Bearer {token}"} if token else {}
                    return await http.post(path, json=rpc, headers={**accept, **extra})

                token = await new_token(http)
                for bad in (None, "wrong"):
                    response = await post("/mcp", bad)
                    assert response.status_code == 401
                    assert response.headers["www-authenticate"] == "Bearer"
                assert (await post("/mcp", token)).status_code == 200  # no redirect
                assert (await post("/mcp/mcp", token)).status_code == 404

                auth = {"Authorization": f"Bearer {token}"}
                assert (await http.post("/api/me/logout", headers=auth)).status_code == 204
                assert (await post("/mcp", token)).status_code == 401
                assert (await http.get("/health")).status_code == 200

    asyncio.run(scenario())


@pytest.mark.parametrize("token", [None, "wrong"])
def test_official_client_rejects_missing_or_invalid_token(real_app, token):
    statuses = []

    async def record(response):
        statuses.append(response.status_code)

    async def scenario():
        async with real_app.router.lifespan_context(real_app):
            async with http_client(real_app, token) as http:
                http.event_hooks = {"response": [record]}
                transport = streamable_http_client(f"{BASE}/mcp", http_client=http)
                with pytest.RaisesGroup(MCPError, flatten_subgroups=True):
                    async with Client(transport) as client:
                        await client.list_tools()

    asyncio.run(scenario())
    assert statuses and set(statuses) == {401}


def test_token_revoked_during_a_client_session(real_app):
    statuses = []
    # Valid-looking arguments, so only authentication can stop these calls.
    calls = {
        "search_restaurants": {}, "get_menu": {"restaurant_id": "R001"},
        "add_to_cart": {"dish_id": "D0001"}, "view_cart": {}, "preview_order": {},
        "place_order": {"confirmation_id": "x"}, "track_order": {"order_id": "x"},
        "cancel_order": {"order_id": "x"},
    }
    assert list(calls) == TOOLS

    async def record(response):
        statuses.append(response.status_code)

    async def scenario():
        async with real_app.router.lifespan_context(real_app):
            seed()
            async with http_client(real_app) as http:
                token = await new_token(http)
            async with http_client(real_app, token) as http:
                transport = streamable_http_client(f"{BASE}/mcp", http_client=http)
                async with Client(transport) as client:
                    assert (await client.call_tool("view_cart", {})).structured_content["ok"]
                    response = await http.post("/api/me/logout")
                    assert response.status_code == 204
                    http.event_hooks = {"response": [record]}
                    for name, arguments in calls.items():
                        with pytest.raises(MCPError):
                            await client.call_tool(name, arguments)
            db = mongodb_module.mongodb.database
            assert db.carts.count_documents({}) == 0
            assert db.orders.count_documents({}) == 0

    asyncio.run(scenario())
    assert statuses == [401] * len(TOOLS)


def test_suite_cannot_reach_a_remote_database():
    assert os.environ["MONGODB_URI"] == ""
    with socket.socket() as sock, pytest.raises(RuntimeError):
        sock.connect(("192.0.2.1", 27017))  # reserved documentation address


def test_authentication_over_tcp(real_app):
    async def rejected(base, token):
        async with http_client(None, token, base) as http:
            response = await http.post("/mcp", json={})
            assert response.status_code == 401
            assert response.headers["www-authenticate"] == "Bearer"
            with pytest.RaisesGroup(MCPError, flatten_subgroups=True):
                async with Client(streamable_http_client(f"{base}/mcp", http_client=http)) as c:
                    await c.list_tools()

    async def scenario():
        async with running(real_app, "tcp") as (_, base):
            async with http_client(None, base=base) as http:
                token = await new_token(http)
                for bad in (None, "wrong"):
                    await rejected(base, bad)
                auth = {"Authorization": f"Bearer {token}"}
                assert (await http.post("/api/me/logout", headers=auth)).status_code == 204
            await rejected(base, token)  # revoked

    asyncio.run(scenario())
