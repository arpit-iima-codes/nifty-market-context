"""Tests for app/mcp_server.py — tool functions called directly (in-process)."""
import copy
import importlib

import pytest


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("REDIS_URL", "")
    monkeypatch.setenv("PUBLISH_TOKEN", "mcp-secret")

    import app.storage as storage_mod
    importlib.reload(storage_mod)
    import app.mcp_server as mcp_mod
    importlib.reload(mcp_mod)

    return mcp_mod


def test_empty_read(isolated_env):
    result = isolated_env.get_latest_market_context()
    assert result["status"] == "empty"


def test_publish_wrong_token_rejected(isolated_env):
    from app.schema import example_payload

    result = isolated_env.publish_market_context(
        payload=example_payload(),
        publish_token="wrong",
    )
    assert result["status"] == "unauthorized"
    # Nothing saved
    assert isolated_env.get_latest_market_context()["status"] == "empty"


def test_publish_bad_payload_rejected(isolated_env):
    result = isolated_env.publish_market_context(
        payload={"overall_bias_label": "bullish"},
        publish_token="mcp-secret",
    )
    assert result["status"] == "invalid"
    assert "error" in result
    assert isolated_env.get_latest_market_context()["status"] == "empty"


def test_publish_trade_language_rejected(isolated_env):
    from app.schema import example_payload

    data = copy.deepcopy(example_payload())
    data["summary"] = "Traders should go long here."
    result = isolated_env.publish_market_context(
        payload=data,
        publish_token="mcp-secret",
    )
    assert result["status"] == "invalid"


def test_publish_good_payload_succeeds_and_visible(isolated_env):
    from app.schema import example_payload

    result = isolated_env.publish_market_context(
        payload=example_payload(),
        publish_token="mcp-secret",
    )
    assert result["status"] == "published"
    assert "generated_at_ist" in result

    read_back = isolated_env.get_latest_market_context()
    assert read_back["market"] == "NIFTY50"
    assert read_back["overall_bias_label"] == "cautious"
