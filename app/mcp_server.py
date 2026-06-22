"""FastMCP server — exposes market-context tools and a schema resource.

Mounted at /mcp on the FastAPI app (Streamable HTTP transport).
Calls storage and schema in-process — no HTTP loopback.
"""
from __future__ import annotations

import json
import os
from typing import Any

from dotenv import load_dotenv
from fastmcp import FastMCP

from app import schema as schema_mod
from app import storage
from pydantic import ValidationError

load_dotenv()

mcp = FastMCP(
    name="nifty-market-context",
    instructions=(
        "Tools for reading and publishing the live NIFTY Market Context document. "
        "Use get_latest_market_context to read. Use publish_market_context ONLY after "
        "the human has explicitly said 'Publish' — never speculatively."
    ),
)


# ---------------------------------------------------------------------------
# Tool: get_latest_market_context
# ---------------------------------------------------------------------------

@mcp.tool(
    description=(
        "Return the latest published Nifty market-context JSON, "
        "or a message if none exists."
    )
)
def get_latest_market_context() -> dict[str, Any]:
    doc = storage.get_latest()
    if doc is None:
        return {"status": "empty", "message": "No context published yet."}
    return doc


# ---------------------------------------------------------------------------
# Tool: publish_market_context
# ---------------------------------------------------------------------------

@mcp.tool(
    description=(
        "Writes/overwrites the live market context shown on the Decision Cockpit. "
        "IMPORTANT: Only call this AFTER the human has explicitly approved by saying 'Publish'. "
        "Requires the publish_token matching the server PUBLISH_TOKEN env var. "
        "The payload must conform to the MarketContext JSON schema "
        "(fetch it with resource 'schema://market-context' first if needed)."
    )
)
def publish_market_context(
    payload: dict[str, Any],
    publish_token: str,
) -> dict[str, Any]:
    expected = os.getenv("PUBLISH_TOKEN", "changeme")
    if not publish_token or publish_token != expected:
        return {"status": "unauthorized", "message": "Invalid or missing publish_token."}

    try:
        ctx = schema_mod.validate_payload(payload)
    except ValidationError as exc:
        return {
            "status": "invalid",
            "error": exc.errors(include_url=False),
        }

    serialised = ctx.model_dump(mode="json")
    storage.save_latest(serialised)
    return {"status": "published", "generated_at_ist": serialised["generated_at_ist"]}


# ---------------------------------------------------------------------------
# Resource: schema://market-context
# ---------------------------------------------------------------------------

@mcp.resource(
    uri="schema://market-context",
    description="JSON Schema for the MarketContext document. Fetch this to understand the required payload shape before calling publish_market_context.",
    mime_type="application/json",
)
def market_context_schema() -> str:
    return json.dumps(schema_mod.MarketContext.model_json_schema(), indent=2)
