"""FastMCP server exposing market-context tools and a schema resource.

Mounted at /mcp on the FastAPI app using Streamable HTTP transport.
Calls storage and schema in-process, with no HTTP loopback.
"""
from __future__ import annotations

import json
import os
from typing import Any

from dotenv import load_dotenv
from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import ValidationError

from app import schema as schema_mod
from app import storage

load_dotenv()

mcp = FastMCP(
    name="nifty-market-context",
    instructions=(
        "Tools for reading and publishing the live NIFTY Market Context document. "
        "Use get_latest_market_context to read the current public context. "
        "Use get_market_context_schema before publishing to confirm the required payload shape. "
        "Use publish_market_context only when publishing is explicitly approved by the user "
        "or by a pre-approved scheduled workflow, such as a ChatGPT Task that says automatic "
        "publishing is allowed. Never publish speculatively."
    ),
)


# ---------------------------------------------------------------------------
# Tool: get_latest_market_context
# ---------------------------------------------------------------------------

@mcp.tool(
    description=(
        "Use this when ChatGPT needs to read the latest published NIFTY market-context JSON. "
        "This is a safe read-only operation. It returns a public market-context document, "
        "or an empty status message if no context has been published yet."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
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
        "Use this when ChatGPT needs to publish or overwrite the live NIFTY market context "
        "shown on the Decision Cockpit. This is a write action that updates public state. "
        "Call it only after explicit user approval, or from a pre-approved scheduled workflow "
        "whose instructions allow automatic publishing. Requires publish_token matching the "
        "server PUBLISH_TOKEN environment variable. The payload must conform to the "
        "MarketContext JSON schema; call get_market_context_schema before publishing."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=False,
        openWorldHint=True,
    ),
)
def publish_market_context(
    payload: dict[str, Any],
    publish_token: str,
) -> dict[str, Any]:
    expected = os.getenv("PUBLISH_TOKEN", "")
    if not expected:
        raise RuntimeError("PUBLISH_TOKEN is not configured on the server.")
    if not publish_token or publish_token != expected:
        raise PermissionError("Invalid or missing publish_token.")

    try:
        ctx = schema_mod.validate_payload(payload)
    except ValidationError as exc:
        # exc.json() is safe to round-trip through JSON; exc.errors() can contain
        # non-serializable values that break FastMCP's structured-output serializer.
        return {
            "status": "invalid",
            "errors": json.loads(exc.json(include_url=False)),
        }

    serialised = ctx.model_dump(mode="json")
    storage.save_latest(serialised)
    saved = storage.get_latest() or serialised
    return {
        "status": "published",
        "published_at": saved.get("published_at", ""),
        "generated_at_ist": serialised["generated_at_ist"],
    }


# ---------------------------------------------------------------------------
# Tool: get_market_context_schema (also exposed as a resource below)
# ---------------------------------------------------------------------------

@mcp.tool(
    description=(
        "Use this when ChatGPT needs the JSON Schema for the MarketContext document. "
        "This is a safe read-only operation. Call it before publish_market_context to learn "
        "required field names, types, and allowed enum values."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
def get_market_context_schema() -> dict:
    return schema_mod.MarketContext.model_json_schema()


# ---------------------------------------------------------------------------
# Resource: schema://market-context
# ---------------------------------------------------------------------------

@mcp.resource(
    uri="schema://market-context",
    description=(
        "JSON Schema for the MarketContext document. Fetch this to understand the "
        "required payload shape before calling publish_market_context."
    ),
    mime_type="application/json",
)
def market_context_schema() -> str:
    return json.dumps(schema_mod.MarketContext.model_json_schema(), indent=2)
