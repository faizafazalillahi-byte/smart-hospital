from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..realtime import manager

router = APIRouter(tags=["Realtime"])


@router.websocket("/ws/queue")
async def queue_socket(ws: WebSocket):
    """Browser yahan connect rehta hai. Queue badalte hi server paigham bhejta hai."""
    await manager.connect(ws)
    try:
        while True:
            message = await ws.receive_text()
            if message == "ping":  # browser kabhi kabhi ping bhejta hai, taake connection zinda rahe
                await ws.send_text("pong")
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(ws)
