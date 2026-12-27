# Twiggy Genie

**AI-powered food ordering assistant** built with Gemini, FastAPI, MongoDB and the Model Context Protocol (MCP).

Twiggy Genie lets users describe food preferences in natural language, discover restaurants and dishes, manage a cart, preview an order and confirm it through a web interface.

## Features

- User profile and authentication with diet, allergies, city and budget.
- Restaurant and menu discovery.
- AI-powered conversational food recommendations.
- MCP server with eight tools:
  - `search_restaurants`
  - `get_menu`
  - `add_to_cart`
  - `view_cart`
  - `preview_order`
  - `place_order`
  - `track_order`
  - `cancel_order`
- Cart management and order preview.
- Explicit order confirmation through the interface.
- Order history, status refresh and cancellation.
- Diet and allergen checks.
- Restaurant and dish dataset ingestion.

## Tech Stack

- **Backend:** Python, FastAPI
- **AI:** Google Gemini
- **Tool integration:** MCP, Streamable HTTP
- **Database:** MongoDB
- **Frontend:** HTML, CSS and JavaScript
- **Testing:** pytest

## Project Structure

```text
twiggy-genie/
├── backend/
│   ├── agent/
│   ├── app/
│   │   ├── database/
│   │   ├── models/
│   │   ├── routes/
│   │   └── services/
│   ├── data/
│   ├── docs/
│   ├── evaluation/
│   ├── mcp_server/
│   ├── simulator/
│   ├── static/
│   ├── tests/
│   ├── .env.example
│   ├── Dockerfile
│   └── requirements.txt
├── .gitignore
└── README.md
```

## Local Setup

Requirements: Python 3.13+, MongoDB connection and a Gemini API key.

```cmd
cd backend
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
```

Configure the required environment variables in `backend/.env`:

- `MONGODB_URI`
- `DATABASE_NAME`
- `GEMINI_API_KEY`
- `JWT_SECRET`

Never commit `.env` or share its credentials.

## Run the Application

From the `backend` directory:

```cmd
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open the web interface:

`http://127.0.0.1:8000/app/`

API documentation:

`http://127.0.0.1:8000/docs`

MCP endpoint:

`http://127.0.0.1:8000/mcp`

## Run Tests

From the `backend` directory:

```cmd
.venv\Scripts\python -m pytest -q
```

**Local test result:** 93 passed, 68 skipped.

The web ordering flow was also manually tested, including restaurant search, menu discovery, cart operations, order preview, order placement, order history, status refresh and cancellation.

## Demo Scope and Limitations

This is a prototype. Orders and their lifecycle are simulated in the application database. No real restaurant order is dispatched, no payment is collected, and no real delivery tracking is provided.

Evaluation metrics and production deployment are not claimed in this repository.

## Security

- Keep API keys and database credentials in `.env`.
- `.env` and virtual environments are excluded through `.gitignore`.
- Use test data when demonstrating the application.
