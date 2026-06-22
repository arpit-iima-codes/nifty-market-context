"""Pydantic v2 schema for the NIFTY Market Context document.

The outer shape is a HARD CONTRACT — the Cockpit UI depends on it never changing.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class AllowedBiasLabel(str, Enum):
    risk_on = "risk_on"
    risk_off = "risk_off"
    cautious = "cautious"
    neutral = "neutral"
    mixed = "mixed"
    supportive = "supportive"
    headwind = "headwind"


class FactorLabel(str, Enum):
    supportive = "supportive"
    neutral = "neutral"
    headwind = "headwind"


class SessionEnum(str, Enum):
    pre_market = "pre_market"
    mid_session = "mid_session"
    post_market = "post_market"
    event = "event"


class SourceTier(str, Enum):
    whitelist = "whitelist"
    other = "other"


# ---------------------------------------------------------------------------
# Forbidden-word validator
# ---------------------------------------------------------------------------

_FORBIDDEN_PHRASES = [
    "buy", "sell", "long", "short", "target", "stoploss", "stop loss",
    "entry", "exit", "book profit", "sl", "tp",
]

# Build a combined regex: multi-word phrases first (longer match priority),
# then single words with word boundaries.
_MULTI_WORD = [p for p in _FORBIDDEN_PHRASES if " " in p]
_SINGLE_WORD = [p for p in _FORBIDDEN_PHRASES if " " not in p]

_FORBIDDEN_RE = re.compile(
    r"(?i)"
    + "("
    + "|".join(
        [re.escape(p) for p in _MULTI_WORD]
        + [r"\b" + re.escape(w) + r"\b" for w in _SINGLE_WORD]
    )
    + ")"
)


def _check_no_trade_language(value: str, field_name: str) -> str:
    m = _FORBIDDEN_RE.search(value)
    if m:
        raise ValueError(
            f"Field '{field_name}' contains forbidden directional word: '{m.group()}'. "
            "Describe market context only — never recommend a trade action."
        )
    return value


# ---------------------------------------------------------------------------
# Sub-models
# ---------------------------------------------------------------------------

class Factor(BaseModel):
    factor: str
    label: FactorLabel
    note: str
    source_ids: list[str] = Field(default_factory=list)

    @field_validator("note")
    @classmethod
    def note_no_trade_language(cls, v: str) -> str:
        return _check_no_trade_language(v, "note")


class Conflict(BaseModel):
    topic: str
    view_a: str
    view_b: str
    source_ids: list[str] = Field(default_factory=list)


class Source(BaseModel):
    id: str
    title: str
    url: str
    published_at: datetime
    tier: SourceTier


# ---------------------------------------------------------------------------
# Root model
# ---------------------------------------------------------------------------

IST = timezone(timedelta(hours=5, minutes=30))


class MarketContext(BaseModel):
    schema_version: str = "1.0"
    generated_at_ist: datetime
    session: SessionEnum
    market: str = "NIFTY50"
    overall_bias_label: AllowedBiasLabel
    summary: str = Field(min_length=1, max_length=600)
    macro_context: list[Factor]
    micro_context: list[Factor]
    consensus: list[str]
    conflicts: list[Conflict]
    key_levels_context: str
    sources: list[Source]
    disclaimers: list[str] = Field(
        default_factory=lambda: [
            "Not investment advice. No entry, exit, or position-sizing recommendations."
        ]
    )

    @field_validator("generated_at_ist")
    @classmethod
    def must_be_timezone_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("generated_at_ist must be timezone-aware (ISO 8601 with +05:30).")
        return v

    @field_validator("summary")
    @classmethod
    def summary_no_trade_language(cls, v: str) -> str:
        return _check_no_trade_language(v, "summary")

    @field_validator("key_levels_context")
    @classmethod
    def key_levels_no_trade_language(cls, v: str) -> str:
        return _check_no_trade_language(v, "key_levels_context")


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def validate_payload(data: dict[str, Any]) -> MarketContext:
    """Parse and validate a raw dict; raises ValidationError on failure."""
    return MarketContext.model_validate(data)


def example_payload() -> dict[str, Any]:
    """Return a valid sample document for tests and documentation."""
    return {
        "schema_version": "1.0",
        "generated_at_ist": "2024-01-15T09:15:00+05:30",
        "session": "pre_market",
        "market": "NIFTY50",
        "overall_bias_label": "cautious",
        "summary": (
            "Global cues are mixed with US futures marginally positive while Asian markets "
            "show cautious sentiment ahead of Fed minutes. Domestic FII flow data from "
            "yesterday showed net outflows, tempering optimism."
        ),
        "macro_context": [
            {
                "factor": "US Fed Minutes",
                "label": "headwind",
                "note": "Markets pricing in 'higher for longer'; risk appetite subdued globally.",
                "source_ids": ["src-1"],
            },
            {
                "factor": "Crude Oil",
                "label": "neutral",
                "note": "Brent at $83, within recent range; no decisive directional pressure.",
                "source_ids": ["src-2"],
            },
        ],
        "micro_context": [
            {
                "factor": "FII Flow",
                "label": "headwind",
                "note": "Net outflows of ₹1,200 Cr yesterday; domestic institutions partially absorbed.",
                "source_ids": ["src-3"],
            },
            {
                "factor": "India VIX",
                "label": "headwind",
                "note": "VIX at 14.5, slightly elevated vs 30-day average of 13.2.",
                "source_ids": [],
            },
        ],
        "consensus": [
            "Broad agreement that range-bound conditions persist in the near term.",
            "Global uncertainty warrants measured participation.",
        ],
        "conflicts": [
            {
                "topic": "DII vs FII sentiment",
                "view_a": "DIIs showing accumulation in large-caps, suggesting domestic confidence.",
                "view_b": "FIIs remain net sellers, indicating caution on emerging-market exposure.",
                "source_ids": ["src-3"],
            }
        ],
        "key_levels_context": (
            "The 22,000 area has acted as a consolidation zone over the past two weeks. "
            "The 22,400 zone marks a cluster of recent distribution activity visible in OI data. "
            "22,200 aligns with the 50-day moving average and has seen repeated tests."
        ),
        "sources": [
            {
                "id": "src-1",
                "title": "Fed Minutes — FOMC January 2024",
                "url": "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
                "published_at": "2024-01-10T19:00:00+00:00",
                "tier": "whitelist",
            },
            {
                "id": "src-2",
                "title": "Brent Crude Spot — Reuters",
                "url": "https://www.reuters.com/markets/commodities/",
                "published_at": "2024-01-15T04:00:00+00:00",
                "tier": "whitelist",
            },
            {
                "id": "src-3",
                "title": "NSE FII/DII Data",
                "url": "https://www.nseindia.com/reports/fii-dii",
                "published_at": "2024-01-14T18:30:00+05:30",
                "tier": "whitelist",
            },
        ],
        "disclaimers": [
            "Not investment advice. No entry, exit, or position-sizing recommendations."
        ],
    }
