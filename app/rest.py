"""REST API routes for market-context publish/read."""
from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv
from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app import schema, storage

load_dotenv()

router = APIRouter(prefix="/api/market-context", tags=["market-context"])


def _check_token(authorization: str | None) -> None:
    expected = os.getenv("PUBLISH_TOKEN", "changeme")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Authorization: Bearer <token> header.")
    token = authorization.removeprefix("Bearer ").strip()
    if token != expected:
        raise HTTPException(status_code=401, detail="Invalid publish token.")


@router.get("/latest")
async def get_latest() -> JSONResponse:
    doc = storage.get_latest()
    if doc is None:
        return JSONResponse(status_code=404, content={"detail": "No context published yet."})
    return JSONResponse(content=doc)


@router.get("/history")
async def list_history() -> JSONResponse:
    return JSONResponse(content=storage.get_history_meta())


@router.get("/history/{index}")
async def get_history_entry(index: int) -> JSONResponse:
    entry = storage.get_history_entry(index)
    if entry is None:
        raise HTTPException(status_code=404, detail="History entry not found.")
    return JSONResponse(content=entry)


@router.post("/update")
async def update_context(
    request: Request,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    _check_token(authorization)
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=422, detail="Request body must be valid JSON.")

    try:
        ctx = schema.validate_payload(body)
    except ValidationError as exc:
        # Convert to plain dicts; pydantic error dicts may contain non-JSON-serialisable types
        details = [
            {k: str(v) if not isinstance(v, (str, int, float, bool, type(None))) else v
             for k, v in err.items()}
            for err in exc.errors(include_url=False)
        ]
        raise HTTPException(status_code=422, detail=details)

    payload = ctx.model_dump(mode="json")
    storage.save_latest(payload)
    return {"status": "published", "generated_at_ist": payload["generated_at_ist"]}
