import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app.database import get_db
from app.errors import install_error_handlers
from app.main import app as fastapi_app
from app.middleware import install_request_logging
from tests.test_snapshots import CAMERA, register, send, snapshot, vehicle


def mini_client():
    """A tiny app with the same handlers, plus routes that fail on purpose."""
    mini = FastAPI()
    install_error_handlers(mini)
    install_request_logging(mini)

    @mini.get("/boom")
    def boom():
        raise ValueError("internal secret detail")

    @mini.get("/db-down")
    def db_down():
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    @mini.get("/db-other")
    def db_other():
        raise SQLAlchemyError("something else")

    @mini.get("/items/{item_id}")
    def item(item_id: int):
        return {"id": item_id}

    return TestClient(mini, raise_server_exceptions=False)


class BrokenSession:
    """Pretends the database cannot be reached."""

    def __getattr__(self, name):
        def fail(*args, **kwargs):
            raise OperationalError("SELECT", {}, Exception("connection refused"))
        return fail

    def close(self):
        pass


def break_database():
    def override():
        yield BrokenSession()
    fastapi_app.dependency_overrides[get_db] = override


# ------------------------------------------------------------- error format

def test_not_found_uses_the_standard_format(client):
    r = client.get("/api/v1/cameras/NOPE")
    assert r.status_code == 404
    body = r.json()
    assert body["detail"] == "Camera 'NOPE' not found"
    assert body["code"] == "not_found"
    assert body["request_id"] == r.headers["X-Request-ID"]


def test_conflict_unknown_route_and_wrong_method(client):
    register(client)
    r = client.post("/api/v1/cameras", json={**CAMERA})
    assert r.status_code == 409 and r.json()["code"] == "conflict"

    r = client.get("/no/such/page")
    assert r.status_code == 404 and r.json()["code"] == "not_found"

    r = client.put("/api/v1/cameras")
    assert r.status_code == 405 and r.json()["code"] == "method_not_allowed"


def test_ingestion_errors_have_specific_codes(client):
    register(client)
    send(client, snapshot("new", 1, [vehicle("t1")]))
    assert send(client, snapshot("old", 20, [])).json()["code"] == "stale_snapshot"
    assert send(client, snapshot("fut", -120, [])).json()["code"] == "future_timestamp"
    assert send(client, snapshot("x", 1, []), "NOPE").json()["code"] == "camera_not_found"
    client.delete("/api/v1/cameras/CAM01")
    assert send(client, snapshot("y", 0.5, [])).json()["code"] == "camera_inactive"


def test_validation_errors_list_fields_and_never_echo_input(client):
    bad = {**CAMERA, "camera_id": "CAM9", "latitude": 95,
           "source_url": "http://admin:secret123@10.0.0.1/stream"}
    r = client.post("/api/v1/cameras", json=bad)
    assert r.status_code == 422
    body = r.json()
    assert body["code"] == "validation_error"
    assert body["detail"] == "Request validation failed"
    fields = {e["field"] for e in body["errors"]}
    assert {"body.latitude", "body.source_url"} <= fields
    assert all(set(e) == {"field", "message"} for e in body["errors"])
    assert "secret123" not in r.text           # the password in the URL is not sent back


def test_manual_validation_errors_use_the_same_format(client):
    r = client.get("/api/v1/detections?start_time=2026-12-11T10:00:00")
    assert r.status_code == 422
    assert r.json()["code"] == "validation_error"
    assert "timezone" in r.json()["detail"]


# ------------------------------------------------------------- request id

def test_request_id_is_created_and_can_be_supplied(client):
    r = client.get("/health")
    assert len(r.headers["X-Request-ID"]) == 12

    r = client.get("/api/v1/cameras/NOPE", headers={"X-Request-ID": "trace-42"})
    assert r.headers["X-Request-ID"] == "trace-42"
    assert r.json()["request_id"] == "trace-42"

    r = client.get("/health", headers={"X-Request-ID": "bad id with spaces\nand newline"})
    assert r.headers["X-Request-ID"] != "bad id with spaces"
    assert len(r.headers["X-Request-ID"]) == 12


# ------------------------------------------------------------- unexpected failures

def test_unexpected_error_gives_generic_500_without_details():
    c = mini_client()
    r = c.get("/boom")
    assert r.status_code == 500
    body = r.json()
    assert body["code"] == "internal_error"
    assert body["detail"] == "Internal server error"
    assert "secret" not in r.text and "ValueError" not in r.text and "Traceback" not in r.text
    assert body["request_id"] == r.headers["X-Request-ID"]


def test_unexpected_error_is_logged_with_traceback(caplog):
    c = mini_client()
    with caplog.at_level(logging.ERROR):
        c.get("/boom")
    assert "Unhandled error on GET /boom" in caplog.text
    assert "internal secret detail" in caplog.text     # the team can find the cause in the log


def test_database_down_gives_503_with_retry_after():
    c = mini_client()
    r = c.get("/db-down")
    assert r.status_code == 503
    assert r.json()["code"] == "database_unavailable"
    assert r.headers["Retry-After"] == "5"
    assert "connection refused" not in r.text


def test_other_database_errors_give_500():
    r = mini_client().get("/db-other")
    assert r.status_code == 500 and r.json()["code"] == "database_error"


def test_mini_app_validation_format():
    r = mini_client().get("/items/abc")
    assert r.status_code == 422
    assert r.json()["errors"][0]["field"] == "path.item_id"


# ------------------------------------------------------------- database outage on the real app

def test_real_endpoints_return_503_when_database_is_down(client):
    break_database()
    r = client.get("/api/v1/cameras")
    assert r.status_code == 503 and r.json()["code"] == "database_unavailable"

    r = send(client, snapshot("s1", 1, [vehicle("t1")]))   # the AI pipeline gets a clear "retry later"
    assert r.status_code == 503 and r.headers["Retry-After"] == "5"


def test_health_reports_database_status(client):
    ok = client.get("/health")
    assert ok.status_code == 200 and ok.json() == {"status": "ok", "database": "connected"}

    break_database()
    down = client.get("/health")
    assert down.status_code == 503
    assert down.json() == {"status": "degraded", "database": "unreachable"}


# ------------------------------------------------------------- logging never leaks secrets

def test_request_log_has_one_line_per_request_and_no_secrets(client, caplog):
    caplog.set_level(logging.INFO, logger="vehicle_tracking.requests")
    client.post("/api/v1/cameras", json={**CAMERA, "camera_id": "CAM77"})
    client.get("/api/v1/cameras?limit=5")
    send(client, snapshot("s1", 1, [vehicle("t1", plate="UP32AB1234")]), "CAM77")

    lines = [r.getMessage() for r in caplog.records if r.name == "vehicle_tracking.requests"]
    assert any(l.startswith("POST /api/v1/cameras -> 201") for l in lines)
    assert any(l.startswith("GET /api/v1/cameras -> 200") for l in lines)
    assert any("POST /api/v1/cameras/CAM77/snapshots -> 201" in l for l in lines)
    assert all("rid=" in l and " ms)" in l for l in lines)

    # only OUR server's log lines (the test client library writes its own lines too)
    everything = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("vehicle_tracking"))
    assert "secret123" not in everything                       # RTSP password
    assert client.headers["X-API-Key"] not in everything       # API key
    assert "UP32AB1234" not in everything                      # request bodies are not logged
    assert "limit=5" not in everything                         # query strings are not logged


def test_health_checks_do_not_flood_the_log(client, caplog):
    caplog.set_level(logging.INFO, logger="vehicle_tracking.requests")
    client.get("/health")
    server_lines = [r.getMessage() for r in caplog.records if r.name == "vehicle_tracking.requests"]
    assert server_lines == []
