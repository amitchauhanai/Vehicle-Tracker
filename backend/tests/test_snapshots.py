from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.models import ActiveTrack, Camera, Detection, ProcessedSnapshot

CAMERA = {
    "camera_id": "CAM01",
    "camera_name": "Main Road Camera",
    "source_url": "rtsp://admin:secret123@192.168.1.10:554/stream1",
    "latitude": 26.8467,
    "longitude": 80.9462,
}


def ts(minutes_ago: float) -> str:
    """A UTC timestamp some minutes in the past (tests must not depend on today's date)."""
    moment = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    return moment.isoformat().replace("+00:00", "Z")


def vehicle(track, cls="car", plate=None, global_id=None, confidence=0.9):
    return {
        "local_track_id": track,
        "global_vehicle_id": global_id,
        "vehicle_class": cls,
        "number_plate": plate,
        "confidence": confidence,
    }


def snapshot(snapshot_id, minutes_ago, vehicles):
    return {"snapshot_id": snapshot_id, "captured_at": ts(minutes_ago), "vehicles": vehicles}


def register(client, camera_id="CAM01"):
    r = client.post("/api/v1/cameras", json={**CAMERA, "camera_id": camera_id})
    assert r.status_code == 201


def send(client, payload, camera_id="CAM01"):
    return client.post(f"/api/v1/cameras/{camera_id}/snapshots", json=payload)


def count(db, model):
    return db.scalar(select(func.count()).select_from(model))


def active_track_ids(db):
    rows = db.scalars(select(ActiveTrack.local_track_id).order_by(ActiveTrack.local_track_id))
    return list(rows)


def test_successful_snapshot(client, db_session):
    register(client)
    payload = snapshot("s1", 5, [vehicle("t1", plate="UP32AB1234", global_id="vehicle_5001"),
                                 vehicle("t2", cls="motorcycle")])
    r = send(client, payload)
    assert r.status_code == 201
    assert r.json()["status"] == "accepted"
    assert r.json()["visible_vehicle_count"] == 2
    assert count(db_session, Detection) == 2
    assert count(db_session, ActiveTrack) == 2
    assert count(db_session, ProcessedSnapshot) == 1
    assert db_session.get(Camera, "CAM01").last_seen_at is not None


def test_empty_snapshot_clears_current_but_keeps_history(client, db_session):
    register(client)
    send(client, snapshot("s1", 5, [vehicle("t1"), vehicle("t2")]))
    r = send(client, snapshot("s2", 4, []))
    assert r.status_code == 201
    assert r.json()["visible_vehicle_count"] == 0
    assert count(db_session, ActiveTrack) == 0      # camera sees nothing now
    assert count(db_session, Detection) == 2        # history preserved


def test_snapshot_replaces_current_set(client, db_session):
    register(client)
    send(client, snapshot("s1", 5, [vehicle("t1"), vehicle("t2")]))
    send(client, snapshot("s2", 4, [vehicle("t2"), vehicle("t3")]))
    assert active_track_ids(db_session) == ["t2", "t3"]
    assert count(db_session, Detection) == 4        # 2 + 2 historical rows


def test_duplicate_snapshot_is_idempotent(client, db_session):
    register(client)
    payload = snapshot("s1", 5, [vehicle("t1")])
    assert send(client, payload).status_code == 201
    again = send(client, payload)
    assert again.status_code == 200
    assert again.json()["status"] == "duplicate"
    assert count(db_session, Detection) == 1
    assert count(db_session, ProcessedSnapshot) == 1


def test_same_snapshot_id_allowed_on_different_cameras(client, db_session):
    register(client, "CAM01")
    register(client, "CAM02")
    payload = snapshot("same_id", 5, [vehicle("t1")])
    assert send(client, payload, "CAM01").status_code == 201
    assert send(client, payload, "CAM02").status_code == 201
    assert count(db_session, ProcessedSnapshot) == 2


def test_older_snapshot_rejected_and_state_unchanged(client, db_session):
    register(client)
    send(client, snapshot("new", 2, [vehicle("t_new")]))
    r = send(client, snapshot("old", 10, [vehicle("t_old")]))
    assert r.status_code == 409
    assert "older" in r.json()["detail"]
    assert active_track_ids(db_session) == ["t_new"]
    assert count(db_session, Detection) == 1


def test_invalid_confidence_rejected_and_nothing_stored(client, db_session):
    register(client)
    r = send(client, snapshot("s1", 5, [vehicle("t1", confidence=1.5)]))
    assert r.status_code == 422
    assert count(db_session, ProcessedSnapshot) == 0
    assert count(db_session, Detection) == 0


def test_duplicate_local_track_ids_rejected(client, db_session):
    register(client)
    r = send(client, snapshot("s1", 5, [vehicle("t1"), vehicle("t1")]))
    assert r.status_code == 422
    assert count(db_session, ProcessedSnapshot) == 0


def test_malformed_payloads_rejected(client):
    register(client)
    no_timezone = {"snapshot_id": "s1", "captured_at": "2026-01-01T10:00:00", "vehicles": []}
    assert send(client, no_timezone).status_code == 422
    assert send(client, snapshot("s2", 5, [vehicle("t1", cls="spaceship")])).status_code == 422
    assert send(client, {"snapshot_id": "s3", "captured_at": ts(5)}).status_code == 422  # no vehicles key


def test_future_timestamp_rejected(client):
    register(client)
    r = send(client, snapshot("s1", -120, []))  # 2 hours in the future
    assert r.status_code == 422
    assert "future" in r.json()["detail"]


def test_unknown_and_inactive_camera(client, db_session):
    assert send(client, snapshot("s1", 5, []), "NOPE").status_code == 404
    register(client)
    client.delete("/api/v1/cameras/CAM01")
    r = send(client, snapshot("s1", 5, [vehicle("t1")]))
    assert r.status_code == 409
    assert count(db_session, Detection) == 0


def test_plate_and_class_are_cleaned(client, db_session):
    register(client)
    send(client, snapshot("s1", 5, [vehicle("t1", cls="CAR", plate="up32 ab-1234")]))
    row = db_session.scalar(select(Detection))
    assert row.vehicle_class == "car"
    assert row.number_plate == "UP32AB1234"