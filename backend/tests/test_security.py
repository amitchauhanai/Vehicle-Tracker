import logging

import pytest
from sqlalchemy import func, select

from app.config import Settings
from app.models import Detection
from app.utils.security import check_configuration
from tests.test_snapshots import register, send, snapshot, vehicle


def test_snapshot_without_api_key_is_rejected(client, db_session):
    register(client)
    key = client.headers.pop("X-API-Key")
    r = send(client, snapshot("s1", 1, [vehicle("t1")]))
    assert r.status_code == 401
    body = r.json()
    assert body["code"] == "unauthorized"
    assert body["detail"] == "Missing or invalid API key"
    assert r.headers["WWW-Authenticate"] == "ApiKey"
    assert db_session.scalar(select(func.count()).select_from(Detection)) == 0
    client.headers["X-API-Key"] = key


def test_snapshot_with_wrong_api_key_is_rejected(client, db_session):
    register(client)
    for wrong in ["wrong", "x" * 200, "test-key-for-automated-tests-only "]:
        r = client.post("/api/v1/cameras/CAM01/snapshots",
                        json=snapshot("s1", 1, [vehicle("t1")]),
                        headers={"X-API-Key": wrong})
        assert r.status_code == 401
    assert db_session.scalar(select(func.count()).select_from(Detection)) == 0


def test_snapshot_with_correct_api_key_is_accepted(client):
    register(client)
    assert send(client, snapshot("s1", 1, [vehicle("t1")])).status_code == 201


def test_auth_is_checked_before_anything_else(client):
    """Without a key, a caller learns nothing: not whether a camera exists, not about the schema."""
    register(client)
    client.headers.pop("X-API-Key")
    assert send(client, snapshot("s1", 1, []), "NO_SUCH_CAMERA").status_code == 401
    r = client.post("/api/v1/cameras/CAM01/snapshots", json={"nonsense": True})
    assert r.status_code == 401


def test_failed_login_attempts_are_logged_without_the_key(client, caplog):
    register(client)
    caplog.set_level(logging.WARNING, logger="vehicle_tracking.security")
    secret_guess = "my-secret-guess-123"
    client.post("/api/v1/cameras/CAM01/snapshots", json=snapshot("s1", 1, []),
                headers={"X-API-Key": secret_guess})
    assert "Rejected ingestion request" in caplog.text
    assert secret_guess not in caplog.text


def test_dashboard_endpoints_do_not_need_the_ingestion_key(client):
    client.headers.pop("X-API-Key")
    for url in ["/api/v1/cameras", "/api/v1/vehicles/current", "/api/v1/analytics/current",
                "/api/v1/map/cameras", "/api/v1/detections"]:
        assert client.get(url).status_code == 200, url


# ------------------------------------------------------------- startup check

def test_production_refuses_to_start_with_weak_key():
    for key in ["change-me", "change-me-to-a-long-random-string", "", "short"]:
        with pytest.raises(RuntimeError):
            check_configuration(Settings(environment="production", ingest_api_key=key))


def test_production_accepts_strong_key():
    check_configuration(Settings(environment="production", ingest_api_key="x" * 32))


def test_development_only_warns_about_weak_key(caplog):
    caplog.set_level(logging.WARNING, logger="vehicle_tracking.security")
    check_configuration(Settings(environment="development", ingest_api_key="change-me"))
    assert "INGEST_API_KEY" in caplog.text


def test_camera_write_endpoints_need_api_key_but_reading_is_open(client):
    camera = {
        "camera_id": "CAM77",
        "camera_name": "Test Camera",
        "source_url": "rtsp://user:pass@10.0.0.9/stream",
        "latitude": 26.8,
        "longitude": 80.9,
    }
    key = client.headers.pop("X-API-Key")  # from now on: no key

    assert client.post("/api/v1/cameras", json=camera).status_code == 401

    client.headers["X-API-Key"] = key  # register properly (with key)
    assert client.post("/api/v1/cameras", json=camera).status_code == 201
    client.headers.pop("X-API-Key")

    assert client.patch("/api/v1/cameras/CAM77", json={"camera_name": "New"}).status_code == 401
    assert client.delete("/api/v1/cameras/CAM77").status_code == 401

    # reading stays open (the dashboard needs it)
    assert client.get("/api/v1/cameras").status_code == 200
    assert client.get("/api/v1/cameras/CAM77").status_code == 200
    client.headers["X-API-Key"] = key
