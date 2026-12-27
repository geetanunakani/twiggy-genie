import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.database.mongodb import mongodb
from app.main import app

client = TestClient(app)  # no `with`: lifespan is skipped, so no real database


def test_root_and_health():
    assert client.get("/").status_code == 200
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("alive,code", [(True, 200), (False, 503)])
def test_database_health(monkeypatch, alive, code):
    async def fake_ping():
        return alive

    monkeypatch.setattr(mongodb, "ping", fake_ping)
    assert client.get("/health/database").status_code == code


def test_other_database_names_are_rejected():
    with pytest.raises(ValidationError):
        Settings(database_name="leaddesk")
