"""Tests for app/storage.py — file backend (no Redis)."""
import copy
import os
import importlib

import pytest


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path, monkeypatch):
    """Each test gets its own DATA_DIR so tests don't share state."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("REDIS_URL", "")  # force file mode
    # Re-load storage so the module-level _DATA_DIR picks up the new env var
    import app.storage as storage_mod
    importlib.reload(storage_mod)
    return storage_mod


def test_empty_case_returns_none(isolated_data_dir):
    assert isolated_data_dir.get_latest() is None


def test_save_and_get_round_trip(isolated_data_dir):
    from app.schema import example_payload, validate_payload

    payload = validate_payload(example_payload()).model_dump(mode="json")
    isolated_data_dir.save_latest(payload)

    result = isolated_data_dir.get_latest()
    assert result is not None
    assert result["market"] == "NIFTY50"
    assert result["overall_bias_label"] == "cautious"


def test_overwrite_replaces_latest(isolated_data_dir):
    from app.schema import example_payload, validate_payload

    p1 = validate_payload(example_payload()).model_dump(mode="json")
    p1["market"] = "NIFTY50_v1"
    isolated_data_dir.save_latest(p1)

    p2 = copy.deepcopy(p1)
    p2["market"] = "NIFTY50_v2"
    isolated_data_dir.save_latest(p2)

    result = isolated_data_dir.get_latest()
    assert result["market"] == "NIFTY50_v2"


def test_history_appended(isolated_data_dir, tmp_path):
    from app.schema import example_payload, validate_payload

    payload = validate_payload(example_payload()).model_dump(mode="json")
    isolated_data_dir.save_latest(payload)
    isolated_data_dir.save_latest(payload)

    history_file = tmp_path / "history.jsonl"
    assert history_file.exists()
    lines = history_file.read_text().strip().splitlines()
    assert len(lines) == 2
