"""WebSocket ka manager: connected browsers ko 'queue badal gayi' ka paigham bhejta hai.

Paigham me sirf event ka naam aur doctor_id hota hai (koi patient data nahi).
Browser paigham milte hi REST API se apna naya data le leta hai, jahan login aur role check hota hai.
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
                with anyio.fail_after(2):  # sust client baqi sab ko na roke
                    await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()


def notify(event: str, doctor_id: int | None = None):
    """Normal (sync) endpoints se broadcast karne ka tareeqa. Hamesha db.commit() ke BAAD call karein."""
    try:
        anyio.from_thread.run(manager.broadcast, {"event": event, "doctor_id": doctor_id})
    except RuntimeError:
        pass  # server ke bahar (jaise seed script) koi connected client hota hi nahi
