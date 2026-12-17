from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..realtime import manager

router = APIRouter(tags=["Realtime"])


@router.websocket("/ws/queue")
async def queue_socket(ws: WebSocket):
    """The browser stays connected here. The server sends a message as soon as the queue changes."""
    await manager.connect(ws)
    try:
        while True:
            message = await ws.receive_text()
            if message == "ping":  # the browser sometimes sends a ping to keep the connection alive
                await ws.send_text("pong")
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(ws)
