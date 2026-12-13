from tests.test_snapshots import CAMERA, register, send, snapshot, vehicle


def setup_two_cameras(client):
    register(client, "CAM01")  # Main Road Camera, 26.8467 / 80.9462
    r = client.post("/api/v1/cameras", json={
        **CAMERA, "camera_id": "CAM02", "camera_name": "Market Road Camera",
        "latitude": 26.8500, "longitude": 80.9500,
    })
    assert r.status_code == 201


def track(client, vehicle_id="V1", **params):
    return client.get(f"/api/v1/tracking/global/{vehicle_id}", params=params)


def test_cross_camera_tracking_is_chronological(client):
    setup_two_cameras(client)
    send(client, snapshot("a1", 10, [vehicle("t1", global_id="V1", plate="UP32AB1234", confidence=0.9)]), "CAM01")
    send(client, snapshot("b1", 5, [vehicle("t7", global_id="V1", confidence=0.95)]), "CAM02")
    send(client, snapshot("a2", 1, [vehicle("t4", global_id="V1")]), "CAM01")

    r = track(client)
    assert r.status_code == 200
    body = r.json()
    assert body["global_vehicle_id"] == "V1"
    assert body["vehicle_class"] == "car"
    assert body["number_plate"] == "UP32AB1234"
    assert body["total_observations"] == 3
    assert body["truncated"] is False

    cams = [o["camera_id"] for o in body["observations"]]
    assert cams == ["CAM01", "CAM02", "CAM01"]
    times = [o["observed_at"] for o in body["observations"]]
    assert times == sorted(times)

    first, second = body["observations"][0], body["observations"][1]
    assert first["camera_name"] == "Main Road Camera"
    assert first["camera_latitude"] == 26.8467
    assert first["camera_longitude"] == 80.9462
    assert second["camera_name"] == "Market Road Camera"
    assert second["camera_latitude"] == 26.85
    assert second["camera_longitude"] == 80.95


def test_camera_sequence_merges_consecutive_sightings(client):
    setup_two_cameras(client)
    send(client, snapshot("a1", 10, [vehicle("t1", global_id="V1")]), "CAM01")
    send(client, snapshot("a2", 9, [vehicle("t1", global_id="V1")]), "CAM01")
    send(client, snapshot("a3", 8, [vehicle("t1", global_id="V1")]), "CAM01")
    send(client, snapshot("b1", 5, [vehicle("t7", global_id="V1")]), "CAM02")

    body = track(client).json()
    assert body["total_observations"] == 4
    seq = body["camera_sequence"]
    assert [v["camera_id"] for v in seq] == ["CAM01", "CAM02"]
    assert seq[0]["observation_count"] == 3
    assert seq[0]["first_seen_at"] < seq[0]["last_seen_at"]
    assert seq[1]["observation_count"] == 1


def test_only_the_requested_vehicle_is_returned(client):
    setup_two_cameras(client)
    send(client, snapshot("a1", 5, [vehicle("t1", global_id="V1"),
                                    vehicle("t2", global_id="V2", cls="bus"),
                                    vehicle("t3")]), "CAM01")
    body = track(client, "V2").json()
    assert body["vehicle_class"] == "bus"
    assert body["total_observations"] == 1


def test_unknown_vehicle_404(client):
    setup_two_cameras(client)
    assert track(client, "NOPE").status_code == 404


def test_limit_keeps_newest_and_flags_truncation(client):
    setup_two_cameras(client)
    send(client, snapshot("a1", 10, [vehicle("t1", global_id="V1")]), "CAM01")
    send(client, snapshot("b1", 5, [vehicle("t7", global_id="V1")]), "CAM02")
    send(client, snapshot("a2", 1, [vehicle("t4", global_id="V1")]), "CAM01")
    body = track(client, limit=2).json()
    assert body["total_observations"] == 3
    assert body["truncated"] is True
    assert [o["camera_id"] for o in body["observations"]] == ["CAM02", "CAM01"]  # the newest two
    assert track(client, limit=0).status_code == 422


def test_response_states_that_coordinates_are_camera_locations(client):
    setup_two_cameras(client)
    send(client, snapshot("a1", 5, [vehicle("t1", global_id="V1")]), "CAM01")
    note = track(client).json()["location_note"]
    assert "NOT the vehicle's GPS" in note
    assert "route" in note


def test_tracking_still_works_after_vehicle_left_and_camera_deactivated(client):
    setup_two_cameras(client)
    send(client, snapshot("a1", 5, [vehicle("t1", global_id="V1")]), "CAM01")
    send(client, snapshot("a2", 1, []), "CAM01")          # vehicle left the view
    client.delete("/api/v1/cameras/CAM01")                 # camera switched off
    body = track(client).json()
    assert body["total_observations"] == 1
    assert body["observations"][0]["camera_name"] == "Main Road Camera"