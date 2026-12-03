"""Garage store + endpoint tests."""
import pytest

from suspensionlab import garage

CONFIG = {
    "bike": {"name": "Spire", "front_travel_mm": 170, "rear_travel_mm": 170},
    "rider": {"name": "Caz", "mass_kg": 80},
    "fork_damper": "rockshox-charger2",
    "shock_damper": "rockshox-superdeluxe-ult",
    "gradient_pct": 12,
}


def test_save_list_get_delete(tmp_path):
    db = str(tmp_path / "jobs.sqlite")
    garage.init_db(db)

    bid = garage.save_bike("Caz's Spire", CONFIG, db)
    listed = garage.list_bikes(db)
    assert len(listed) == 1
    row = listed[0]
    assert row["name"] == "Caz's Spire"
    assert row["front_travel_mm"] == 170
    assert row["fork_damper"] == "rockshox-charger2"

    full = garage.get_bike(bid, db)
    assert full["config"]["gradient_pct"] == 12
    assert full["config"]["rider"]["mass_kg"] == 80
    assert "config_json" not in full

    garage.delete_bike(bid, db)
    assert garage.list_bikes(db) == []
    assert garage.get_bike(bid, db) is None


def test_bikes_endpoints(tmp_path, monkeypatch):
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient

    db = str(tmp_path / "jobs.sqlite")
    monkeypatch.setattr("suspensionlab.jobs.DB_PATH", db)
    garage.init_db(db)

    from suspensionlab.api import app
    client = TestClient(app)

    bid = client.post("/api/bikes", json={"name": "Spire", "config": CONFIG}).json()["id"]
    assert any(b["id"] == bid for b in client.get("/api/bikes").json())
    got = client.get(f"/api/bikes/{bid}").json()
    assert got["config"]["rider"]["mass_kg"] == 80
    assert client.get("/api/bikes/nope").status_code == 404
    assert client.delete(f"/api/bikes/{bid}").json()["deleted"] == bid
    assert client.get("/api/bikes").json() == []
