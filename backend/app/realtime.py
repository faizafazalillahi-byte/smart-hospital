"""WebSocket manager: sends a 'queue changed' message to connected browsers.

The message contains only the event name and doctor_id (no patient data).
When the browser gets the message, it loads its new data from the REST API, where login and role checks apply.
"""
import anyio
from fastapi import WebSocket


class ConnectionManager:
    def __init__(self):
        self.active: set[WebSocket] = set()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.add(ws)

    def disconnect(self, ws: WebSocket):
        self.active.discard(ws)

    async def broadcast(self, message: dict):
        dead = []
        for ws in list(self.active):
            try:
                with anyio.fail_after(2):  # a slow client must not block the others
                    await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()


def notify(event: str, doctor_id: int | None = None):
    """How to broadcast from normal (sync) endpoints. Always call this AFTER db.commit()."""
    try:
        anyio.from_thread.run(manager.broadcast, {"event": event, "doctor_id": doctor_id})
    except RuntimeError:
        pass  # outside the server (for example the seed script) there are no connected clients
