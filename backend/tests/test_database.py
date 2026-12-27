import asyncio
import collections

from app.config import Settings
from app.database import mongodb as module


def test_one_client_one_database_and_closed(monkeypatch):
    clients, selected = [], []

    class FakeCollection:
        def update_one(self, *args, **kwargs): pass
        def create_index(self, *args, **kwargs): pass

    class FakeClient:
        def __init__(self, *args, **kwargs):
            self.closed = False
            self.admin = self
            clients.append(self)

        def __getitem__(self, name):
            selected.append(name)
            return collections.defaultdict(FakeCollection)

        def command(self, name): pass
        def close(self): self.closed = True

    monkeypatch.setattr(module, "MongoClient", FakeClient)
    settings = Settings(mongodb_uri="mongodb://localhost/leaddesk")
    mongo = module.MongoDB()

    async def scenario():
        await mongo.connect(settings)
        mongo.get_database(settings)
        assert await mongo.ping()
        await mongo.close()

    asyncio.run(scenario())
    assert len(clients) == 1 and clients[0].closed
    assert selected == ["twiggy_genie"]
    assert mongo.client is None
