import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError
from starlette.routing import Route

from app.config import get_settings
from app.database import sync
from app.database.mongodb import mongodb
from app.routes import auth, health, profile, chat, orders
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from mcp_server.server import McpEndpoint

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


mcp_endpoint = McpEndpoint(sync.get_db)


def mount_mcp(app: FastAPI, endpoint: McpEndpoint) -> None:
    """Serve MCP at exactly /mcp. Tests use this too, so they match production.

    Route, not app.mount(): Route leaves the request path as /mcp, which is what
    the SDK app inside matches (streamable_http_path="/mcp"). A Mount at /mcp
    would strip that prefix, so the endpoint would move to /mcp/mcp.
    """
    app.router.routes.append(Route("/mcp", endpoint=endpoint))


@asynccontextmanager
async def lifespan(app: FastAPI):
    await mongodb.connect(get_settings())
    try:
        async with mcp_endpoint.run():
            yield
    finally:
        await mongodb.close()


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(chat.router)
mount_mcp(app, mcp_endpoint)
app.include_router(orders.router)
app.mount("/app", StaticFiles(directory=Path(__file__).parent.parent / "static", html=True))


@app.exception_handler(PyMongoError)
@app.exception_handler(sync.DatabaseUnavailable)
def database_error(request: Request, exc: Exception):
    # Type only: driver messages can contain connection details.
    logging.getLogger(__name__).error("Database error (%s)", type(exc).__name__)
    return JSONResponse({"detail": "Database unavailable"}, status_code=503)
