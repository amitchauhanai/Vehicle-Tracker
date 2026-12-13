from datetime import datetime, timedelta, timezone

from app.models import Camera
from tests.test_snapshots import register, send, snapshot, vehicle


def current(client, **params):
    r = client.get("/api/v1/vehicles/current", params=params)
    assert r.status_code == 200
    return r.json()


def camera_row(body, camera_id):
    return next(c for c in body["per_camera_counts"] if c["camera_id"] == camera_id)


def test_empty_system(client):
    body = current(client)
    assert body["total_vehicles"] == 0
    assert body["total_camera_observations"] == 0
    assert body["vehicles"] == []
    assert body["per_camera_counts"] == []


def test_basic_count(client):
    register(client)
    send(client, snapshot("s1", 1, [vehicle("t1", plate="UP32AB1234", global_id="V1"),
                                    vehicle("t2", cls="motorcycle")]))
    body = current(client)
    assert body["total_vehicles"] == 2
    assert body["total_camera_observations"] == 2
    assert camera_row(body, "CAM01")["visible_count"] == 2
    assert camera_row(body, "CAM01")["status"] == "fresh"


def test_count_is_current_not_lifetime(client):
    register(client)
    send(client, snapshot("s1", 2, [vehicle("t1"), vehicle("t2"), vehicle("t3")]))
    send(client, snapshot("s2", 1, [vehicle("t3")]))
    assert current(client)["total_vehicles"] == 1


def test_global_vehicle_counted_once_across_cameras(client):
    register(client, "CAM01")
    register(client, "CAM02")
    send(client, snapshot("a", 1, [vehicle("t1", global_id="V1", plate="UP32AB1234"),
                                   vehicle("t2", cls="motorcycle")]), "CAM01")
    send(client, snapshot("b", 1, [vehicle("t9", global_id="V1"),
                                   vehicle("t10", cls="bus")]), "CAM02")
    body = current(client)
    assert body["total_camera_observations"] == 4   # raw sightings
    assert body["total_vehicles"] == 3              # V1 once + 2 unidentified
    assert camera_row(body, "CAM01")["visible_count"] == 2
    assert camera_row(body, "CAM02")["visible_count"] == 2
    v1 = next(v for v in body["vehicles"] if v["global_vehicle_id"] == "V1")
    assert v1["observed_cameras"] == ["CAM01", "CAM02"]
    assert v1["number_plate"] == "UP32AB1234"


def test_null_global_id_is_never_merged(client):
    register(client, "CAM01")
    register(client, "CAM02")
    # same class AND same plate, but the AI gave no global id -> must stay separate
    send(client, snapshot("a", 1, [vehicle("t1", plate="UP32AB1234")]), "CAM01")
    send(client, snapshot("b", 1, [vehicle("t1", plate="UP32AB1234")]), "CAM02")
    body = current(client)
    assert body["total_vehicles"] == 2
    assert all(v["global_vehicle_id"] is None for v in body["vehicles"])
    assert all(v["local_track_id"] == "t1" for v in body["vehicles"])


def test_same_global_id_twice_in_one_camera(client):
    register(client)
    send(client, snapshot("a", 1, [vehicle("t1", global_id="V1"), vehicle("t2", global_id="V1")]))
    body = current(client)
    assert body["total_camera_observations"] == 2
    assert body["total_vehicles"] == 1


def test_class_and_plate_chosen_from_most_confident_observations(client):
    register(client, "CAM01")
    register(client, "CAM02")
    send(client, snapshot("a", 1, [vehicle("t1", cls="car", global_id="V1", confidence=0.6)]), "CAM01")
    send(client, snapshot("b", 1, [vehicle("t1", cls="truck", global_id="V1", confidence=0.95,
                                           plate="UP32AB1234")]), "CAM02")
    v1 = current(client)["vehicles"][0]
    assert v1["vehicle_class"] == "truck"
    assert v1["number_plate"] == "UP32AB1234"


def test_camera_id_filter(client):
    register(client, "CAM01")
    register(client, "CAM02")
    send(client, snapshot("a", 1, [vehicle("t1", global_id="V1")]), "CAM01")
    send(client, snapshot("b", 1, [vehicle("t9", global_id="V1"), vehicle("t10")]), "CAM02")
    body = current(client, camera_id="CAM01")
    assert body["total_vehicles"] == 1
    assert [c["camera_id"] for c in body["per_camera_counts"]] == ["CAM01"]
    assert body["vehicles"][0]["observed_cameras"] == ["CAM01"]
    assert client.get("/api/v1/vehicles/current?camera_id=NOPE").status_code == 404


def test_inactive_camera_not_counted(client):
    register(client)
    send(client, snapshot("a", 1, [vehicle("t1"), vehicle("t2")]))
    client.delete("/api/v1/cameras/CAM01")
    body = current(client)
    assert body["total_vehicles"] == 0
    assert camera_row(body, "CAM01")["status"] == "inactive"
    assert camera_row(body, "CAM01")["visible_count"] == 0


def test_stale_camera_not_counted(client, db_session):
    register(client, "CAM01")
    register(client, "CAM02")
    send(client, snapshot("a", 1, [vehicle("t1")]), "CAM01")
    send(client, snapshot("b", 1, [vehicle("t2"), vehicle("t3")]), "CAM02")

    # pretend CAM02 went silent 10 minutes ago (timeout is 60 seconds)
    cam2 = db_session.get(Camera, "CAM02")
    cam2.last_seen_at = datetime.now(timezone.utc) - timedelta(minutes=10)
    db_session.commit()

    body = current(client)
    assert body["total_vehicles"] == 1
    assert camera_row(body, "CAM01")["status"] == "fresh"
    assert camera_row(body, "CAM02")["status"] == "stale"
    assert camera_row(body, "CAM02")["visible_count"] == 0


def test_camera_without_any_snapshot(client):
    register(client)
    body = current(client)
    assert body["per_camera_counts"][0]["status"] == "no_data"
    assert body["total_vehicles"] == 0