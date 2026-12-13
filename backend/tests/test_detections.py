from tests.test_snapshots import register, send, snapshot, vehicle, ts


def fill(client):
    """Three snapshots over time in two cameras."""
    register(client, "CAM01")
    register(client, "CAM02")
    send(client, snapshot("a1", 10, [vehicle("t1", global_id="V1", plate="UP32AB1234"),
                                     vehicle("t2", cls="bus")]), "CAM01")
    send(client, snapshot("b1", 5, [vehicle("t9", global_id="V1", plate="UP32AB1234")]), "CAM02")
    send(client, snapshot("a2", 1, [vehicle("t3", cls="truck")]), "CAM01")


def listing(client, **params):
    r = client.get("/api/v1/detections", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def test_history_is_kept_and_sorted_newest_first(client):
    fill(client)
    body = listing(client)
    assert body["total"] == 4
    times = [d["observed_at"] for d in body["items"]]
    assert times == sorted(times, reverse=True)


def test_filter_by_camera_class_plate_and_global_id(client):
    fill(client)
    assert listing(client, camera_id="CAM02")["total"] == 1
    assert listing(client, vehicle_class="bus")["total"] == 1
    assert listing(client, global_vehicle_id="V1")["total"] == 2
    assert listing(client, number_plate="UP32AB1234")["total"] == 2
    assert listing(client, number_plate="up32 ab-1234")["total"] == 2   # cleaned like on ingestion
    assert listing(client, number_plate="XX00XX0000")["total"] == 0
    assert listing(client, camera_id="CAM01", vehicle_class="car")["total"] == 1


def test_filter_by_time_range(client):
    fill(client)
    assert listing(client, start_time=ts(6))["total"] == 2          # the 5 and 1 minute-old ones
    assert listing(client, end_time=ts(6))["total"] == 2            # the 10 minute-old ones
    assert listing(client, start_time=ts(6), end_time=ts(3))["total"] == 1


def test_pagination(client):
    fill(client)
    page1 = listing(client, limit=3, offset=0)
    page2 = listing(client, limit=3, offset=3)
    assert page1["total"] == 4
    assert len(page1["items"]) == 3
    assert len(page2["items"]) == 1
    ids = [d["detection_id"] for d in page1["items"] + page2["items"]]
    assert len(set(ids)) == 4


def test_invalid_filters_rejected(client):
    fill(client)
    assert client.get("/api/v1/detections?limit=1000").status_code == 422
    assert client.get("/api/v1/detections?offset=-1").status_code == 422
    assert client.get("/api/v1/detections?vehicle_class=spaceship").status_code == 422
    assert client.get("/api/v1/detections?start_time=2026-12-11T10:00:00").status_code == 422  # no timezone
    assert client.get("/api/v1/detections", params={"start_time": ts(1), "end_time": ts(5)}).status_code == 422
    assert client.get("/api/v1/detections?number_plate=---").status_code == 422


def test_get_single_detection(client):
    fill(client)
    first = listing(client)["items"][0]
    r = client.get(f"/api/v1/detections/{first['detection_id']}")
    assert r.status_code == 200
    assert r.json() == first
    assert client.get("/api/v1/detections/99999").status_code == 404
    assert client.get("/api/v1/detections/abc").status_code == 422


def test_vehicle_history_endpoint(client):
    fill(client)
    r = client.get("/api/v1/detections/history/V1")
    assert r.status_code == 200
    assert r.json()["total"] == 2
    assert {d["camera_id"] for d in r.json()["items"]} == {"CAM01", "CAM02"}
    assert client.get("/api/v1/detections/history/NOPE").status_code == 404


def test_history_survives_camera_deactivation(client):
    fill(client)
    client.delete("/api/v1/cameras/CAM01")
    assert listing(client)["total"] == 4