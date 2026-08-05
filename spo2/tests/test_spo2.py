import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_normal_spo2():
    resp = client.post("/api/v1/spo2/evaluate", json={"spo2": 97, "patient_id": "P001"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["alert_tier"] == 0
    assert data["alert_label"] == "NORMAL"
    assert data["severity"] == "green"


def test_borderline_spo2():
    resp = client.post("/api/v1/spo2/evaluate", json={"spo2": 93, "patient_id": "P002"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["alert_tier"] == 1
    assert data["alert_label"] == "BORDERLINE"
    assert data["severity"] == "yellow"


def test_hypoxemia():
    resp = client.post("/api/v1/spo2/evaluate", json={"spo2": 89, "patient_id": "P003"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["alert_tier"] == 2
    assert data["alert_label"] == "HYPOXEMIA"
    assert data["severity"] == "orange"


def test_severe_hypoxemia():
    resp = client.post("/api/v1/spo2/evaluate", json={"spo2": 80, "patient_id": "P004"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["alert_tier"] == 3
    assert data["alert_label"] == "SEVERE_HYPOXEMIA"
    assert data["severity"] == "red"


def test_missing_spo2_value():
    resp = client.post("/api/v1/spo2/evaluate", json={"patient_id": "P005"})
    assert resp.status_code == 422


def test_thresholds_endpoint():
    resp = client.get("/api/v1/spo2/thresholds")
    assert resp.status_code == 200
    data = resp.json()
    assert "thresholds" in data
    assert data["source"] == "WHO/ESC 2022"


def test_health_check():
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
