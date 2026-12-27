"""Runs against an in-memory fake, and also a LOCAL MongoDB if TEST_MONGODB_URI is set."""
import copy
import os
import uuid

import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient
from pymongo.uri_parser import parse_uri

from app.database.sync import DatabaseUnavailable, ensure_indexes, get_db
from app.main import app

BODY = {"diet": "veg", "allergens": ["peanuts"], "city": "Hyderabad", "budget": 500}


class FakeCollection:
    def __init__(self):
        self.docs = {}

    def insert_one(self, doc):
        assert doc["_id"] not in self.docs
        self.docs[doc["_id"]] = copy.deepcopy(doc)

    def _match(self, query):
        doc = self.docs.get(query["_id"])
        ok = doc is not None and all(doc.get(k) == v for k, v in query.items())
        return doc if ok else None

    def find_one(self, query):
        return copy.deepcopy(self._match(query))

    def update_one(self, query, update):
        if doc := self._match(query):
            doc.update(update["$set"])

    def find_one_and_update(self, query, update, **_):
        self.update_one(query, update)
        return self.find_one(query)

    def find(self):
        return list(self.docs.values())


class FakeDB(dict):
    def __missing__(self, name):
        self[name] = FakeCollection()
        return self[name]


@pytest.fixture(params=["fake", "real"])
def db(request):
    if request.param == "fake":
        yield FakeDB()
        return
    uri = os.getenv("TEST_MONGODB_URI")
    if not uri:
        pytest.skip("set TEST_MONGODB_URI to a local MongoDB to run")
    assert all(h in ("localhost", "127.0.0.1") for h, _ in parse_uri(uri)["nodelist"])
    name = f"tg_test_{uuid.uuid4().hex[:8]}"
    with MongoClient(uri, tz_aware=True) as mongo:
        ensure_indexes(mongo[name])
        yield mongo[name]
        mongo.drop_database(name)


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


def new_user(client, **changes):
    response = client.post("/api/eval/token", json={**BODY, **changes})
    assert response.status_code == 201
    data = response.json()
    return data, {"Authorization": f"Bearer {data['token']}"}


def test_token_creation_and_fresh_users(client):
    first, _ = new_user(client)
    second, _ = new_user(client)
    assert first["user_id"] != second["user_id"] and first["token"] != second["token"]
    assert first["user"]["allergens"] == ["peanut"]
    assert first["user"]["address"] is None


@pytest.mark.parametrize("change", [
    {"diet": "vegan"}, {"budget": 0}, {"budget": -5}, {"budget": "500"},
    {"city": "  "}, {"city": "X"}, {"city": "Pune {$ne: 1}"}, {"city": 5}, {"budget": None},
    {"allergens": "peanut"}, {"allergens": ["peanut", "fish"]}, {"allergens": [""]},
    {"user_id": "chosen"},
])
def test_invalid_requests(client, db, change):
    assert client.post("/api/eval/token", json={**BODY, **change}).status_code == 422


@pytest.mark.parametrize("field", ["diet", "allergens", "city", "budget"])
def test_missing_fields(client, field):
    body = {k: v for k, v in BODY.items() if k != field}
    assert client.post("/api/eval/token", json=body).status_code == 422


@pytest.mark.parametrize("headers", [
    {}, {"Authorization": "Bearer wrong"}, {"Authorization": "Basic abc"},
    {"Authorization": "Bearer"},
])
def test_bad_tokens(client, headers):
    assert client.get("/api/me", headers=headers).status_code == 401
    assert client.patch("/api/me", json={"diet": "jain"}, headers=headers).status_code == 401


def test_read_and_update_profile(client):
    data, headers = new_user(client)
    assert client.get("/api/me", headers=headers).json() == data["user"]
    changes = {"diet": "jain", "allergens": ["nuts"], "city": "pune",
               "budget": 750, "address": "12 MG Road"}
    updated = client.patch("/api/me", json=changes, headers=headers).json()
    assert updated["allergens"] == ["peanut", "tree_nut"]
    assert (updated["city"], updated["budget"], updated["address"]) == ("Pune", 750, "12 MG Road")
    assert client.get("/api/me", headers=headers).json()["diet"] == "jain"


@pytest.mark.parametrize("changes", [
    {}, {"user_id": "x"}, {"_id": "x"}, {"created_at": "2020-01-01"}, {"diet": None},
    {"budget": None},
])
def test_protected_or_empty_updates(client, changes):
    _, headers = new_user(client)
    assert client.patch("/api/me", json=changes, headers=headers).status_code == 422


def test_users_are_isolated(client):
    a, headers_a = new_user(client)
    b, headers_b = new_user(client, city="Delhi")
    client.patch(f"/api/me?user_id={b['user_id']}", json={"city": "Pune"}, headers=headers_a)
    assert client.get("/api/me", headers=headers_b).json()["city"] == "Delhi"
    mine = client.get(f"/api/me?user_id={b['user_id']}", headers=headers_a).json()
    assert mine["user_id"] == a["user_id"]


def test_only_hashes_are_stored(client, db):
    data, _ = new_user(client)
    stored = repr(list(db["auth_tokens"].find())) + repr(list(db["users"].find()))
    assert data["token"] not in stored


def test_revoked_token(client):
    _, headers = new_user(client)
    assert client.post("/api/me/logout", headers=headers).status_code == 204
    assert client.get("/api/me", headers=headers).status_code == 401


def test_database_unavailable(client):
    def down():
        raise DatabaseUnavailable

    app.dependency_overrides[get_db] = down
    assert client.post("/api/eval/token", json=BODY).status_code == 503


def test_response_contract(client):
    data, _ = new_user(client)
    assert set(data) == {"token", "token_type", "user_id", "user"}
    assert data["token_type"] == "bearer" and data["user_id"] == data["user"]["user_id"]


@pytest.mark.parametrize("sent,stored", [
    ("Warangal", "Warangal"), ("  new   delhi ", "new delhi"),
    ("bangalore", "Bengaluru"), ("హైదరాబాద్", "హైదరాబాద్"),
])
def test_any_city_is_accepted(client, sent, stored):
    data, _ = new_user(client, city=sent)
    assert data["user"]["city"] == stored


def test_every_allergen_is_kept(client):
    canonical = ["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"]
    data, _ = new_user(client, allergens=canonical + ["Peanuts"])
    assert data["user"]["allergens"] == canonical


def test_unsupported_allergen_message(client):
    response = client.post("/api/eval/token", json={**BODY, "allergens": ["sesame"]})
    assert response.status_code == 422
    assert "unsupported allergen(s): 'sesame'" in response.json()["detail"][0]["msg"]
