import asyncio
import time
from datetime import datetime, timedelta, timezone

from app.models import Camera
from app.websocket.manager import ConnectionManager, manager
from app.websocket.watcher import detect_status_changes
from tests.test_snapshots import register, send, snapshot, vehicle


def wait_until(condition, seconds=2.0):
    end = time.time() + seconds
    while time.time() < end:
        if condition():
            return True
        time.sleep(0.02)
    return condition()


# ------------------------------------------------------------- the endpoint

def test_connect_and_ping(client):
    with client.websocket_connect("/ws/live") as ws:
        first = ws.receive_json()
        assert first["event"] == "connected"
        assert "server_time" in first
        ws.send_text("ping")
        assert ws.receive_json() == {"event": "pong"}


def test_snapshot_is_pushed_to_clients(client):
    register(client, "CAM01")
    register(client, "CAM02")
    with client.websocket_connect("/ws/live") as ws:
        assert ws.receive_json()["event"] == "connected"

        send(client, snapshot("a", 2, [vehicle("t1", global_id="V1", plate="UP32AB1234"),
                                       vehicle("t2", cls="motorcycle")]), "CAM01")
        msg = ws.receive_json()
        assert msg["event"] == "vehicle_snapshot_updated"
        assert msg["camera_id"] == "CAM01"
        assert msg["captured_at"].endswith("Z")
        assert msg["visible_vehicle_count"] == 2
        assert msg["system_unique_vehicle_count"] == 2
        assert len(msg["vehicles"]) == 2
        first = next(v for v in msg["vehicles"] if v["local_track_id"] == "t1")
        assert first == {
            "local_track_id": "t1", "global_vehicle_id": "V1", "vehicle_class": "car",
            "number_plate": "UP32AB1234", "confidence": 0.9,
        }

        counts = ws.receive_json()
        assert counts["event"] == "vehicle_count_updated"
        assert counts["total_vehicles"] == 2
        assert counts["vehicles_by_class"]["car"] == 1
        assert counts["vehicles_by_class"]["motorcycle"] == 1
        assert counts["cameras"]["fresh"] == 1 and counts["cameras"]["stale"] == 1  # CAM02: no data yet

        # same physical car now also seen by CAM02 -> still counted once system-wide
        send(client, snapshot("b", 1, [vehicle("t9", global_id="V1"), vehicle("t10", cls="bus")]), "CAM02")
        msg = ws.receive_json()
        assert msg["camera_id"] == "CAM02"
        assert msg["visible_vehicle_count"] == 2
        assert msg["system_unique_vehicle_count"] == 3
        counts = ws.receive_json()
        assert counts["total_vehicles"] == 3 and counts["total_camera_observations"] == 4


def test_empty_snapshot_is_pushed(client):
    register(client)
    with client.websocket_connect("/ws/live") as ws:
        ws.receive_json()
        send(client, snapshot("a", 1, []))
        msg = ws.receive_json()
        assert msg["event"] == "vehicle_snapshot_updated"
        assert msg["visible_vehicle_count"] == 0 and msg["vehicles"] == []
        assert msg["system_unique_vehicle_count"] == 0


def test_every_client_receives_the_update(client):
    register(client)
    with client.websocket_connect("/ws/live") as first, client.websocket_connect("/ws/live") as second:
        first.receive_json()
        second.receive_json()
        assert manager.connection_count == 2
        send(client, snapshot("a", 1, [vehicle("t1")]))
        assert first.receive_json()["camera_id"] == "CAM01"
        assert second.receive_json()["camera_id"] == "CAM01"


def test_duplicate_and_rejected_snapshots_are_not_pushed(client):
    register(client)
    with client.websocket_connect("/ws/live") as ws:
        ws.receive_json()
        good = snapshot("s1", 5, [vehicle("t1"), vehicle("t2")])
        assert send(client, good).status_code == 201
        ws.receive_json()   # snapshot event
        ws.receive_json()   # count event

        assert send(client, good).status_code == 200                                   # duplicate
        assert send(client, snapshot("old", 20, [vehicle("t3")])).status_code == 409    # older
        assert send(client, snapshot("bad", 1, [vehicle("t1", confidence=2)])).status_code == 422

        # the next message must belong to this NEW snapshot (one vehicle),
        # proving that none of the three requests above were broadcast
        assert send(client, snapshot("s2", 1, [vehicle("t9")])).status_code == 201
        msg = ws.receive_json()
        assert msg["event"] == "vehicle_snapshot_updated"
        assert msg["visible_vehicle_count"] == 1


def test_disconnected_client_does_not_break_the_server(client):
    register(client)
    start = manager.connection_count
    with client.websocket_connect("/ws/live") as stays:
        stays.receive_json()
        with client.websocket_connect("/ws/live") as leaves:
            leaves.receive_json()
            assert manager.connection_count == start + 2
        assert wait_until(lambda: manager.connection_count == start + 1)

        assert send(client, snapshot("a", 1, [vehicle("t1")])).status_code == 201
        assert stays.receive_json()["event"] == "vehicle_snapshot_updated"
    assert wait_until(lambda: manager.connection_count == start)


def test_snapshots_work_without_any_client_connected(client):
    register(client)
    assert manager.connection_count == 0
    assert send(client, snapshot("a", 1, [vehicle("t1")])).status_code == 201


# ------------------------------------------------------------- the manager itself

class FakeSocket:
    def __init__(self, behaviour="ok"):
        self.behaviour = behaviour
        self.received = []

    async def accept(self):
        pass

    async def send_json(self, message):
        if self.behaviour == "broken":
            raise RuntimeError("connection is closed")
        if self.behaviour == "slow":
            await asyncio.sleep(5)
        self.received.append(message)


def test_manager_drops_broken_clients_and_keeps_the_rest():
    async def scenario():
        mgr = ConnectionManager(send_timeout=0.2)
        good, broken, slow = FakeSocket("ok"), FakeSocket("broken"), FakeSocket("slow")
        for ws in (good, broken, slow):
            await mgr.connect(ws)
        assert mgr.connection_count == 3

        await mgr.broadcast({"event": "x"})
        assert good.received == [{"event": "x"}]
        assert mgr.connection_count == 1            # broken and slow ones were removed

        await mgr.broadcast({"event": "y"})         # still works afterwards
        assert good.received[-1] == {"event": "y"}

        mgr.disconnect(broken)                       # disconnecting twice is harmless
        await ConnectionManager().broadcast({"event": "nobody"})   # no clients: no error

    asyncio.run(scenario())


# ------------------------------------------------------------- camera status watcher

def check(session_factory, previous):
    with session_factory() as db:
        return detect_status_changes(db, previous)


def test_status_watcher_reports_changes(client, session_factory):
    register(client, "CAM01")
    send(client, snapshot("a", 1, [vehicle("t1")]))

    state, messages = check(session_factory, None)          # first check: only remembers
    assert messages == [] and state["CAM01"]["status"] == "fresh"

    state, messages = check(session_factory, state)         # nothing changed
    assert messages == []

    with session_factory() as db:                           # camera goes silent
        db.get(Camera, "CAM01").last_seen_at = datetime.now(timezone.utc) - timedelta(minutes=10)
        db.commit()
    state, messages = check(session_factory, state)
    assert [m["event"] for m in messages] == ["camera_status_updated", "vehicle_count_updated"]
    assert messages[0]["camera_id"] == "CAM01"
    assert messages[0]["previous_status"] == "fresh" and messages[0]["status"] == "stale"
    assert messages[0]["is_active"] is True
    assert messages[1]["total_vehicles"] == 0

    client.delete("/api/v1/cameras/CAM01")                  # camera deactivated
    state, messages = check(session_factory, state)
    assert messages[0]["status"] == "inactive" and messages[0]["is_active"] is False

    register(client, "CAM02")                               # new camera appears
    state, messages = check(session_factory, state)
    assert messages[0]["camera_id"] == "CAM02"
    assert messages[0]["previous_status"] is None and messages[0]["status"] == "no_data"