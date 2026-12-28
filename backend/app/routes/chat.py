
import logging
import os
import time
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.routes.dependencies import CurrentUser
from agent.genie import chat_with_genie

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["genie"])


calls: dict[str, list[float]] = {}  # per-process rate limit


class HistoryMessage(BaseModel):
    role: Literal["user", "model"]
    text: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    history: list[HistoryMessage] = Field(default_factory=list, max_length=12)


@router.post("/chat")
async def chat(
    payload: ChatRequest,
    request: Request,
    current_user: CurrentUser,
):
    authorization = request.headers.get("authorization")

    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
        )

    # Never build this from the Host header: the user's token is sent to it.
    mcp_url = os.getenv("MCP_SERVER_URL")

    if not mcp_url:
      raise HTTPException(
        status_code=503,
        detail="MCP server URL is not configured",
      )
    now = time.monotonic()
    recent = [t for t in calls.get(current_user["_id"], []) if now - t < 60]
    if len(recent) >= 10:
        raise HTTPException(429, "Too many messages. Wait a minute.")
    calls[current_user["_id"]] = recent + [now]

    try:
        result = await chat_with_genie(
            message=payload.message,
            token=authorization.removeprefix("Bearer ").strip(),
            mcp_url=mcp_url,
            history=[
                item.model_dump()
                for item in payload.history
            ],
        )

        return {
            "ok": True,
            "reply": result["reply"],
            "tool_calls": result["tool_calls"],
        }

    except Exception:
        logger.exception(
            "Genie chat request failed for authenticated user"
        )
        raise HTTPException(
            status_code=502,
            detail="Genie could not process this request. Please try again.",
        )
