"""Tests for app/schema.py — Pydantic v2 MarketContext validation."""
import copy

import pytest
from pydantic import ValidationError

from app.schema import example_payload, validate_payload


def test_valid_payload_passes():
    ctx = validate_payload(example_payload())
    assert ctx.market == "NIFTY50"
    assert ctx.overall_bias_label.value == "cautious"


def test_bad_bias_label_fails():
    data = copy.deepcopy(example_payload())
    data["overall_bias_label"] = "bullish"  # not in AllowedBiasLabel
    with pytest.raises(ValidationError) as exc_info:
        validate_payload(data)
    errors = exc_info.value.errors()
    assert any("overall_bias_label" in str(e) for e in errors)


def test_forbidden_word_in_note_fails():
    data = copy.deepcopy(example_payload())
    data["macro_context"][0]["note"] = "buy the dip when price is low"
    with pytest.raises(ValidationError) as exc_info:
        validate_payload(data)
    msg = str(exc_info.value)
    assert "buy" in msg.lower()


def test_forbidden_word_in_summary_fails():
    data = copy.deepcopy(example_payload())
    data["summary"] = "Consider going long on NIFTY here."
    with pytest.raises(ValidationError) as exc_info:
        validate_payload(data)
    msg = str(exc_info.value)
    assert "long" in msg.lower()


def test_forbidden_word_in_key_levels_fails():
    data = copy.deepcopy(example_payload())
    data["key_levels_context"] = "Stoploss is at 21800."
    with pytest.raises(ValidationError) as exc_info:
        validate_payload(data)
    msg = str(exc_info.value)
    assert "stoploss" in msg.lower()


def test_naive_datetime_rejected():
    data = copy.deepcopy(example_payload())
    data["generated_at_ist"] = "2024-01-15T09:15:00"  # no tz info
    with pytest.raises(ValidationError):
        validate_payload(data)


def test_summary_too_long_fails():
    data = copy.deepcopy(example_payload())
    data["summary"] = "x" * 601
    with pytest.raises(ValidationError):
        validate_payload(data)


def test_schema_version_default():
    ctx = validate_payload(example_payload())
    assert ctx.schema_version == "1.0"


def test_disclaimer_default_present():
    data = copy.deepcopy(example_payload())
    del data["disclaimers"]
    ctx = validate_payload(data)
    assert len(ctx.disclaimers) == 1
    assert "Not investment advice" in ctx.disclaimers[0]
