from datetime import datetime, timedelta, timezone

from app.models import Camera
from tests.test_snapshots import register, send, snapshot, ts, vehicle

ALL_CLASSES = {"car", "bus", "truck", "motorcycle", "bicycle", "auto_rickshaw", "other"}


def current(client):
    r = client.get("/api/v1/analytics/current")
    assert r.status_code == 200, r.text
    return r.json()


def history(client, **params):
    r = client.get("/api/v1/analytics/history", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def fill(client):
    register(client, "CAM01")
    register(client, "CAM02")
    send(client, snapshot("a1", 10, [vehicle("t1", global_id="V1", plate="UP32AB1234"),
                                     vehicle("t2", cls="bus")]), "CAM01")
    send(client, snapshot("b1", 5, [vehicle("t9", global_id="V1")]), "CAM02")
    send(client, snapshot("a2", 1, [vehicle("t3", cls="truck")]), "CAM01")


# ------------------------------------------------------------- current

def test_current_analytics_empty_system(client):
    body = current(client)
    assert body["total_vehicles"] == 0
    assert body["total_camera_observations"] == 0
    assert set(body["vehicles_by_class"]) == ALL_CLASSES
    assert all(n == 0 for n in body["vehicles_by_class"].values())
    assert body["cameras"] == {"total": 0, "active": 0, "inactive": 0, "fresh": 0, "stale": 0}


def test_current_counts_by_class_use_unique_vehicles(client):
    register(client, "CAM01")
    register(client, "CAM02")
    send(client, snapshot("a", 1, [vehicle("t1", global_id="V1"),
                                   vehicle("t2", cls="motorcycle")]), "CAM01")
    send(client, snapshot("b", 1, [vehicle("t9", global_id="V1"),
                                   vehicle("t10", cls="bus")]), "CAM02")
    body = current(client)
    assert body["total_vehicles"] == 3
    assert body["total_camera_observations"] == 4
    assert body["vehicles_by_class"]["car"] == 1            # V1 counted once
    assert body["vehicles_by_class"]["motorcycle"] == 1
    assert body["vehicles_by_class"]["bus"] == 1
    assert body["vehicles_by_class"]["truck"] == 0
    assert sum(body["vehicles_by_class"].values()) == body["total_vehicles"]
    counts = {c["camera_id"]: c["visible_count"] for c in body["per_camera_counts"]}
    assert counts == {"CAM01": 2, "CAM02": 2}


def test_current_camera_health_summary(client, db_session):
    for cam in ["CAM01", "CAM02", "CAM03", "CAM04"]:
        register(client, cam)
    send(client, snapshot("a", 1, [vehicle("t1")]), "CAM01")      # will stay fresh
    send(client, snapshot("b", 1, [vehicle("t1")]), "CAM02")      # will become stale
    # CAM03: never sends data -> no_data
    send(client, snapshot("d", 1, [vehicle("t1")]), "CAM04")      # will be deactivated
    client.delete("/api/v1/cameras/CAM04")

    cam2 = db_session.get(Camera, "CAM02")
    cam2.last_seen_at = datetime.now(timezone.utc) - timedelta(minutes=10)
    db_session.commit()

    body = current(client)
    assert body["cameras"] == {"total": 4, "active": 3, "inactive": 1, "fresh": 1, "stale": 2}
    assert body["total_vehicles"] == 1                            # only CAM01 counts


# ------------------------------------------------------------- history

def test_history_totals(client):
    fill(client)
    body = history(client)
    assert body["totals"] == {"detections": 4, "unique_vehicles": 1, "unidentified_detections": 2}
    assert "unique_vehicles" in body["note"]


def test_history_by_class_and_by_camera(client):
    fill(client)
    body = history(client)
    classes = {c["vehicle_class"]: c for c in body["by_class"]}
    assert classes["car"] == {"vehicle_class": "car", "detections": 2, "unique_vehicles": 1}
    assert classes["bus"]["detections"] == 1 and classes["bus"]["unique_vehicles"] == 0
    assert classes["truck"]["detections"] == 1

    cameras = {c["camera_id"]: c for c in body["by_camera"]}
    assert cameras["CAM01"]["detections"] == 3
    assert cameras["CAM01"]["camera_name"] == "Main Road Camera"
    assert cameras["CAM02"]["detections"] == 1
    assert cameras["CAM02"]["unique_vehicles"] == 1


def test_history_filters(client):
    fill(client)
    assert history(client, camera_id="CAM02")["totals"]["detections"] == 1
    assert history(client, vehicle_class="bus")["totals"]["detections"] == 1
    assert history(client, camera_id="CAM01", vehicle_class="car")["totals"]["detections"] == 1
    assert history(client, start_time=ts(6))["totals"]["detections"] == 2
    assert history(client, start_time=ts(6), end_time=ts(3))["totals"]["detections"] == 1
    assert client.get("/api/v1/analytics/history?camera_id=NOPE").status_code == 404


def test_history_default_window_is_last_24_hours(client):
    register(client)
    send(client, snapshot("old", 30 * 60, [vehicle("t1")]))      # 30 hours ago
    send(client, snapshot("new", 1, [vehicle("t2")]))
    assert history(client)["totals"]["detections"] == 1
    assert history(client, start_time=ts(31 * 60))["totals"]["detections"] == 2


def test_history_timeline_is_continuous_and_adds_up(client):
    fill(client)
    body = history(client)
    points = body["timeline"]
    assert len(points) in (24, 25)
    starts = [datetime.fromisoformat(p["bucket_start"].replace("Z", "+00:00")) for p in points]
    assert all(b - a == timedelta(hours=1) for a, b in zip(starts, starts[1:]))
    assert sum(p["detections"] for p in points) == body["totals"]["detections"] == 4

    daily = history(client, interval="day")["timeline"]
    assert sum(p["detections"] for p in daily) == 4
    assert len(daily) in (1, 2)


def test_history_empty_range_gives_zero_filled_timeline(client):
    body = history(client)
    assert body["totals"] == {"detections": 0, "unique_vehicles": 0, "unidentified_detections": 0}
    assert body["by_class"] == [] and body["by_camera"] == []
    assert len(body["timeline"]) in (24, 25)
    assert all(p["detections"] == 0 for p in body["timeline"])


def test_history_invalid_requests(client):
    assert client.get("/api/v1/analytics/history?interval=week").status_code == 422
    assert client.get("/api/v1/analytics/history?vehicle_class=spaceship").status_code == 422
    assert client.get("/api/v1/analytics/history?start_time=2026-12-11T10:00:00").status_code == 422
    assert client.get("/api/v1/analytics/history", params={"start_time": ts(1), "end_time": ts(5)}).status_code == 422
    too_long = client.get("/api/v1/analytics/history", params={"start_time": ts(400 * 24 * 60)})
    assert too_long.status_code == 422
    assert "too large" in too_long.json()["detail"]