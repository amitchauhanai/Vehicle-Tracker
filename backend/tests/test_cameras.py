CAMERA = {
    "camera_id": "CAM01",
    "camera_name": "Main Road Camera",
    "source_url": "rtsp://admin:secret123@192.168.1.10:554/stream1",
    "latitude": 26.8467,
    "longitude": 80.9462,
}


def make_camera(client, **overrides):
    return client.post("/api/v1/cameras", json={**CAMERA, **overrides})


def test_register_camera_success(client):
    r = make_camera(client)
    assert r.status_code == 201
    body = r.json()
    assert body["camera_id"] == "CAM01"
    assert body["is_active"] is True
    assert body["last_seen_at"] is None


def test_rtsp_url_and_password_never_exposed(client):
    r = make_camera(client)
    assert "source_url" not in r.json()
    assert "secret123" not in r.text
    assert "secret123" not in client.get("/api/v1/cameras").text
    assert "secret123" not in client.get("/api/v1/cameras/CAM01").text


def test_invalid_latitude_and_longitude(client):
    assert make_camera(client, latitude=95).status_code == 422
    assert make_camera(client, longitude=-181).status_code == 422


def test_invalid_source_url(client):
    assert make_camera(client, source_url="http://example.com/video").status_code == 422
    assert make_camera(client, source_url="not a url").status_code == 422


def test_duplicate_camera_rejected(client):
    assert make_camera(client).status_code == 201
    r = make_camera(client)
    assert r.status_code == 409


def test_get_camera_and_not_found(client):
    make_camera(client)
    assert client.get("/api/v1/cameras/CAM01").status_code == 200
    assert client.get("/api/v1/cameras/NOPE").status_code == 404


def test_list_cameras_with_filter(client):
    make_camera(client)
    make_camera(client, camera_id="CAM02", camera_name="Market Road")
    client.delete("/api/v1/cameras/CAM02")
    assert len(client.get("/api/v1/cameras").json()) == 2
    active = client.get("/api/v1/cameras?is_active=true").json()
    assert [c["camera_id"] for c in active] == ["CAM01"]


def test_update_camera(client):
    make_camera(client)
    r = client.patch(
        "/api/v1/cameras/CAM01",
        json={"camera_name": "New Name", "latitude": 26.9},
    )
    assert r.status_code == 200
    assert r.json()["camera_name"] == "New Name"
    assert r.json()["latitude"] == 26.9
    assert r.json()["longitude"] == 80.9462  # untouched


def test_update_rejects_empty_null_and_bad_values(client):
    make_camera(client)
    assert client.patch("/api/v1/cameras/CAM01", json={}).status_code == 422
    assert client.patch("/api/v1/cameras/CAM01", json={"camera_name": None}).status_code == 422
    assert client.patch("/api/v1/cameras/CAM01", json={"latitude": 123}).status_code == 422
    assert client.patch("/api/v1/cameras/NOPE", json={"camera_name": "x"}).status_code == 404


def test_deactivate_keeps_camera(client):
    make_camera(client)
    r = client.delete("/api/v1/cameras/CAM01")
    assert r.status_code == 200
    assert r.json()["is_active"] is False
    # still there, history preserved
    assert client.get("/api/v1/cameras/CAM01").json()["is_active"] is False
    # deleting twice is fine
    assert client.delete("/api/v1/cameras/CAM01").status_code == 200
    assert client.delete("/api/v1/cameras/NOPE").status_code == 404


def test_reactivate_camera(client):
    make_camera(client)
    client.delete("/api/v1/cameras/CAM01")
    r = client.patch("/api/v1/cameras/CAM01", json={"is_active": True})
    assert r.json()["is_active"] is True