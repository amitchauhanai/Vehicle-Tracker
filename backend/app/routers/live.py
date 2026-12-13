import logging
from datetime import datetime, timezone

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.websocket.events import iso
from app.websocket.manager import manager

logger = logging.getLogger("vehicle_tracking.websocket")

router = APIRouter(tags=["Real-time (WebSocket)"])


@router.websocket("/ws/live")
async def live_updates(websocket: WebSocket):
    """
    Live updates for dashboards. Connect with  ws://HOST/ws/live

    Messages pushed by the server (all JSON, field "event" tells the type):
    - connected                (once, right after connecting)
    - vehicle_snapshot_updated (a camera sent a new snapshot)
    - vehicle_count_updated    (system-wide live counts changed)
    - camera_status_updated    (a camera became fresh / stale / inactive, or was added)
    - pong                     (answer to the text message "ping")
    """
    await manager.connect(websocket)
    logger.info("WebSocket client connected (%d connected)", manager.connection_count)
    try:
        await websocket.send_json({
            "event": "connected",
            "server_time": iso(datetime.now(timezone.utc)),
            "message": "Listening for live vehicle updates. Send the text 'ping' to test the connection.",
        })
        while True:
            # We do not need messages from the client, but we must keep reading:
            # it is how we notice that the client has gone away.
            text = await websocket.receive_text()
            if text.strip().lower() == "ping":
                await websocket.send_json({"event": "pong"})
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.debug("WebSocket connection ended with an error", exc_info=True)
    finally:
        manager.disconnect(websocket)
        logger.info("WebSocket client disconnected (%d connected)", manager.connection_count)