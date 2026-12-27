# Twiggy Genie

FastAPI + MongoDB backend. Includes the foundation, dataset ingestion,
authentication and profiles, and an MCP server at /mcp with eight tools (docs/mcp.md).

## Setup (Windows PowerShell)
    cd backend
    py -3.13 -m venv .venv
    .\.venv\Scripts\python -m pip install -r requirements.txt
    copy .env.example .env      # then set MONGODB_URI

## Run
    .\.venv\Scripts\python -m pytest -q
    .\.venv\Scripts\python -m app.services.ingestion --dry-run
    .\.venv\Scripts\python -m app.services.ingestion
    .\.venv\Scripts\python -m uvicorn app.main:app --reload

API docs: http://127.0.0.1:8000/docs

## Layout (backend/)
- app/config.py: settings from environment / .env
- app/database/: MongoDB client (mongodb.py) and route dependency (sync.py)
- app/models/: dataset and user schemas
- app/routes/: health, auth, profile
- app/services/: auth, users, ingestion/, commerce/
- data/: restaurants, dishes, intents
- docs/authentication.md: API examples and collections
- mcp_server/: MCP tools
- agent/, evaluation/, simulator/: empty, for later parts

## Database
Database `twiggy_genie` only. Collections: restaurants, dishes, users, auth_tokens,
carts, order_previews, orders, app_metadata. Ingestion upserts by dataset id and never deletes.
Use a MongoDB user limited to `readWrite` on `twiggy_genie`.
