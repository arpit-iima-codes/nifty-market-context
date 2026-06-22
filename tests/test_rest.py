"""Tests for app/rest.py — REST API endpoints."""
import copy
import importlib
import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("REDIS_URL", "")
    monkeypatch.setenv("PUBLISH_TOKEN", "test-secret")

    import app.storage as storage_mod
    importlib.reload(storage_mod)
    import app.rest as rest_mod
    importlib.reload(rest_mod)
    import app.main as main_mod
    importlib.reload(main_mod)

    return TestClient(main_mod.app, raise_server_exceptions=True)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_get_latest_404_before_publish(client):
    r = client.get("/api/market-context/latest")
    assert r.status_code == 404
    assert "no context published yet" in r.json()["detail"].lower()


def test_update_401_without_token(client):
    r = client.post("/api/market-context/update", json={})
    assert r.status_code == 401


def test_update_401_with_wrong_token(client):
    r = client.post(
        "/api/market-context/update",
        json={},
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert r.status_code == 401


def test_update_422_on_bad_payload(client):
    r = client.post(
        "/api/market-context/update",
        json={"overall_bias_label": "bullish"},  # invalid enum
        headers={"Authorization": "Bearer test-secret"},
    )
    assert r.status_code == 422


def test_update_422_on_trade_language(client):
    from app.schema import example_payload

    data = copy.deepcopy(example_payload())
    data["summary"] = "You should sell at this level."
    r = client.post(
        "/api/market-context/update",
        json=data,
        headers={"Authorization": "Bearer test-secret"},
    )
    assert r.status_code == 422


def test_publish_and_read_round_trip(client):
    from app.schema import example_payload

    payload = example_payload()
    r = client.post(
        "/api/market-context/update",
        json=payload,
        headers={"Authorization": "Bearer test-secret"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "published"

    r2 = client.get("/api/market-context/latest")
    assert r2.status_code == 200
    assert r2.json()["market"] == "NIFTY50"
