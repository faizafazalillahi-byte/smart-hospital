from datetime import date
from pathlib import Path

import pytest

from app.services import triage as triage_service
from app.services import wait_model

from .conftest import CRITICAL, NORMAL, walk_in

ROOT = Path(__file__).resolve().parents[2]
WAIT_MODEL = ROOT / "backend" / "ml" / "trained_models" / "wait_time_model.joblib"
TRIAGE_MODEL = ROOT / "backend" / "ml" / "trained_models" / "triage_model.joblib"


def test_websocket_events_on_queue_changes(client, world):
    with client.websocket_connect("/ws/queue") as ws:
        ws.send_text("ping")
        assert ws.receive_text() == "pong"
        appt = walk_in(client, world)
        assert ws.receive_json() == {"event": "queue", "doctor_id": world["d1"]}
        client.post("/queue/call-next", headers=world["doc1"])
        assert ws.receive_json()["event"] == "queue"
        client.post(f"/queue/{appt['id']}/complete", headers=world["doc1"])
        assert ws.receive_json()["event"] == "queue"
        client.patch(f"/doctors/{world['d1']}/availability", json={"is_available": False}, headers=world["doc1"])
        assert ws.receive_json() == {"event": "doctor", "doctor_id": world["d1"]}


@pytest.mark.skipif(not WAIT_MODEL.exists(), reason="Wait-time model train nahi hua (ml/train_wait_model.py chalayein)")
def test_wait_time_ai_model_gives_ordered_ranges(client, world, monkeypatch):
    monkeypatch.setattr(wait_model, "MODEL_PATH", WAIT_MODEL)
    wait_model.reset()
    try:
        for i in range(4):
            walk_in(client, world, f"Pat {i}", age=70 if i == 1 else 30)
        client.post("/queue/call-next", headers=world["doc1"])
        rows = [e for e in client.get("/queue/today", headers=world["doc1"]).json() if e["status"] == "waiting"]
        waits = [e["est_wait_minutes"] for e in rows]
        assert all(e["est_method"] == "ai" and e["est_low"] <= e["est_wait_minutes"] <= e["est_high"] for e in rows)
        assert waits == sorted(waits)                                                   # peeche wale ka wait kam nahi
    finally:
        wait_model.reset()


@pytest.mark.skipif(not TRIAGE_MODEL.exists(), reason="Triage model train nahi hua (ml/train_triage_model.py chalayein)")
def test_triage_ai_model_agrees_on_obvious_cases(client, world, monkeypatch):
    monkeypatch.setattr(triage_service, "MODEL_PATH", TRIAGE_MODEL)
    triage_service.reset()
    try:
        crit = triage_service.assess(35, {k: v for k, v in CRITICAL.items() if k != "symptoms"}, ["shortness_of_breath"])
        calm = triage_service.assess(30, {k: v for k, v in NORMAL.items() if k != "symptoms"}, [])
        assert crit["method"] == "ai+rules" and crit["priority"] == 1
        assert calm["priority"] >= 3 and calm["probabilities"]
        assert abs(sum(calm["probabilities"].values()) - 1) < 0.02
    finally:
        triage_service.reset()
