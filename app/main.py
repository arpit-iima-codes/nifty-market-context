"""FastAPI application entrypoint.

Serves:
  GET  /              — Decision Cockpit HTML page
  GET  /health        — health check
  GET  /api/market-context/latest   — read latest context
  POST /api/market-context/update   — publish new context (token-gated)
  *    /mcp           — FastMCP Streamable HTTP endpoint
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI

from app.cockpit import router as cockpit_router
from app.mcp_server import mcp
from app.rest import router as rest_router

load_dotenv()

# path="/" because this sub-app is already mounted at /mcp in FastAPI
mcp_app = mcp.http_app(path="/", stateless_http=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp_app.lifespan(app):
        yield


app = FastAPI(
    title="NIFTY Market Context",
    description="Publish and serve the live NIFTY market-context document.",
    version="0.1.0",
    lifespan=lifespan,
)

# Mount routers
app.include_router(cockpit_router)
app.include_router(rest_router)

# Mount FastMCP at /mcp (Streamable HTTP transport)
app.mount("/mcp", mcp_app)


@app.get("/health", tags=["ops"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
