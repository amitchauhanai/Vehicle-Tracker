from datetime import datetime, timedelta, timezone

from app.models import Camera
from tests.test_snapshots import CAMERA, register, send, snapshot, vehicle


def add_camera(client, camera_id, name, lat, lon):
    r = client.post("/api/v1/cameras", json={
        **CAMERA, "camera_id": camera_id, "camera_name": name, "latitude": lat, "longitude": lon,
    })
    assert r.status_code == 201


def two_cameras(client):
    add_camera(client, "CAM01", "Main Road Camera", 26.8467, 80.9462)
    add_camera(client, "CAM02", "Market Road Camera", 26.8500, 80.9500)


def cameras_geojson(client, **params):
    r = client.get("/api/v1/map/cameras", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def observations_geojson(client, **params):
    r = client.get("/api/v1/map/observations", params=params)
    assert r.status_code == 200, r.text
    return r.json()


# ------------------------------------------------------------- cameras

def test_camera_geojson_structure_and_coordinate_order(client):
    two_cameras(client)
    body = cameras_geojson(client)
    assert body["type"] == "FeatureCollection"
    assert len(body["features"]) == 2

    first = body["features"][0]
    assert first["type"] == "Feature"
    assert first["id"] == "CAM01"
    assert first["geometry"]["type"] == "Point"
    # GeoJSON order is [longitude, latitude]
    assert first["geometry"]["coordinates"] == [80.9462, 26.8467]
    assert first["properties"]["camera_id"] == "CAM01"
    assert first["properties"]["camera_name"] == "Main Road Camera"
    assert first["properties"]["is_active"] is True


def test_camera_geojson_empty_and_never_leaks_rtsp(client):
    assert cameras_geojson(client) == {"type": "FeatureCollection", "features": []}
    two_cameras(client)
    r = client.get("/api/v1/map/cameras")
    assert "secret123" not in r.text and "rtsp" not in r.text


def test_camera_geojson_status_counts_and_filter(client, db_session):
    for cam_id, name in [("CAM01", "A"), ("CAM02", "B"), ("CAM03", "C"), ("CAM04", "D")]:
        add_camera(client, cam_id, name, 26.8, 80.9)
    send(client, snapshot("a", 1, [vehicle("t1"), vehicle("t2")]), "CAM01")   # fresh
    send(client, snapshot("b", 1, [vehicle("t1")]), "CAM02")                  # will be stale
    # CAM03 never sends -> no_data
    client.delete("/api/v1/cameras/CAM04")                                    # inactive

    cam2 = db_session.get(Camera, "CAM02")
    cam2.last_seen_at = datetime.now(timezone.utc) - timedelta(minutes=10)
    db_session.commit()

    props = {f["id"]: f["properties"] for f in cameras_geojson(client)["features"]}
    assert props["CAM01"]["status"] == "fresh" and props["CAM01"]["visible_count"] == 2
    assert props["CAM02"]["status"] == "stale" and props["CAM02"]["visible_count"] == 0
    assert props["CAM03"]["status"] == "no_data"
    assert props["CAM04"]["status"] == "inactive" and props["CAM04"]["is_active"] is False

    only_active = cameras_geojson(client, is_active="true")["features"]
    assert {f["id"] for f in only_active} == {"CAM01", "CAM02", "CAM03"}
    only_inactive = cameras_geojson(client, is_active="false")["features"]
    assert [f["id"] for f in only_inactive] == ["CAM04"]


# ------------------------------------------------------------- observations

def test_observations_are_placed_at_camera_locations(client):
    two_cameras(client)
    send(client, snapshot("a", 1, [vehicle("t1", global_id="V1", plate="UP32AB1234"),
                                   vehicle("t2", cls="motorcycle")]), "CAM01")
    send(client, snapshot("b", 1, [vehicle("t9", global_id="V1")]), "CAM02")

    body = observations_geojson(client)
    assert body["type"] == "FeatureCollection"
    assert body["total_observations"] == 3          # raw sightings: V1 appears in 2 cameras
    assert len(body["features"]) == 3

    by_id = {f["id"]: f for f in body["features"]}
    f1 = by_id["CAM01:t1"]
    assert f1["geometry"] == {"type": "Point", "coordinates": [80.9462, 26.8467]}
    p = f1["properties"]
    assert p["camera_id"] == "CAM01"
    assert p["camera_name"] == "Main Road Camera"
    assert p["camera_latitude"] == 26.8467
    assert p["camera_longitude"] == 80.9462
    assert p["vehicle_class"] == "car"
    assert p["global_vehicle_id"] == "V1"
    assert p["local_track_id"] == "t1"
    assert p["number_plate"] == "UP32AB1234"
    assert p["position_type"] == "camera_location"
    assert p["observed_at"]

    # vehicle without a global id and without a plate
    f2 = by_id["CAM01:t2"]["properties"]
    assert f2["global_vehicle_id"] is None and f2["number_plate"] is None

    # the same car seen by CAM02 is drawn at CAM02's location
    assert by_id["CAM02:t9"]["geometry"]["coordinates"] == [80.95, 26.85]


def test_observations_state_that_points_are_camera_locations(client):
    note = observations_geojson(client)["note"]
    assert "CAMERA" in note and "NOT the vehicle's GPS" in note


def test_observations_exclude_inactive_and_stale_cameras(client, db_session):
    two_cameras(client)
    add_camera(client, "CAM03", "Third", 26.9, 80.9)
    send(client, snapshot("a", 1, [vehicle("t1")]), "CAM01")
    send(client, snapshot("b", 1, [vehicle("t1")]), "CAM02")
    send(client, snapshot("c", 1, [vehicle("t1")]), "CAM03")

    client.delete("/api/v1/cameras/CAM03")                                   # inactive
    cam2 = db_session.get(Camera, "CAM02")
    cam2.last_seen_at = datetime.now(timezone.utc) - timedelta(minutes=10)   # stale
    db_session.commit()

    cams = {f["properties"]["camera_id"] for f in observations_geojson(client)["features"]}
    assert cams == {"CAM01"}


def test_observations_filters(client):
    two_cameras(client)
    send(client, snapshot("a", 1, [vehicle("t1"), vehicle("t2", cls="bus")]), "CAM01")
    send(client, snapshot("b", 1, [vehicle("t9", cls="bus")]), "CAM02")

    assert observations_geojson(client, camera_id="CAM01")["total_observations"] == 2
    assert observations_geojson(client, vehicle_class="bus")["total_observations"] == 2
    assert observations_geojson(client, camera_id="CAM02", vehicle_class="car")["total_observations"] == 0
    assert client.get("/api/v1/map/observations?camera_id=NOPE").status_code == 404
    assert client.get("/api/v1/map/observations?vehicle_class=spaceship").status_code == 422


def test_observations_empty_when_camera_sees_nothing(client):
    register(client)
    send(client, snapshot("a", 1, []))
    body = observations_geojson(client)
    assert body["features"] == [] and body["total_observations"] == 0