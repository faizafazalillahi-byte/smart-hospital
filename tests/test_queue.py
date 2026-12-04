from datetime import date

from app.services.queue import sort_key

from .conftest import walk_in


def waiting(client, headers):
    return [(e["token_no"], e["position"]) for e in client.get("/queue/today", headers=headers).json()
            if e["status"] == "waiting"]


def test_fcfs_call_next_and_complete(client, world):
    a, b = walk_in(client, world, "First"), walk_in(client, world, "Second")
    called = client.post("/queue/call-next", headers=world["doc1"]).json()
    assert called["token_no"] == a["token_no"] and called["status"] == "in_consultation"
    assert client.post("/queue/call-next", headers=world["doc1"]).status_code == 400        # pehla abhi andar hai
    done = client.post(f"/queue/{called['id']}/complete", headers=world["doc1"]).json()
    assert done["status"] == "completed"
    assert client.post("/queue/call-next", headers=world["doc1"]).json()["token_no"] == b["token_no"]


def test_empty_queue_and_roles(client, world):
    assert client.post("/queue/call-next", headers=world["doc1"]).status_code == 404
    assert client.post("/queue/call-next", headers=world["patient"]).status_code == 403
    assert client.post("/queue/call-next", headers=world["rec"]).status_code == 403


def test_doctor_cannot_touch_other_doctors_patient(client, world):
    appt = walk_in(client, world, "Mine", doctor="d1")
    client.post("/queue/call-next", headers=world["doc1"])
    assert client.post(f"/queue/{appt['id']}/complete", headers=world["doc2"]).status_code == 404
    assert client.post(f"/queue/{appt['id']}/no-show", headers=world["doc2"]).status_code == 403


def test_no_show_moves_queue_forward(client, world):
    a, b = walk_in(client, world, "First"), walk_in(client, world, "Second")
    r = client.post(f"/queue/{a['id']}/no-show", headers=world["rec"])
    assert r.json()["status"] == "no_show"
    assert waiting(client, world["doc1"]) == [(b["token_no"], 1)]


def test_patient_sees_position_and_wait_formula(client, world):
    walk_in(client, world, "First"), walk_in(client, world, "Second")
    me = client.post("/appointments", headers=world["patient"],
                     json={"doctor_id": world["d1"], "appointment_date": str(date.today())}).json()
    status = client.get("/queue/my-status", headers=world["patient"]).json()[0]
    assert status["token_no"] == me["token_no"] and status["position"] == 3 and status["patients_ahead"] == 2
    assert status["est_wait_minutes"] == 20 and status["est_method"] == "formula"          # 2 x 10 min
    summary = client.get(f"/queue/doctor/{world['d1']}").json()                            # public, naam nahi
    assert summary["waiting_count"] == 3 and "patient_name" not in summary


def test_sort_key_rules():
    class T:
        def __init__(self, priority, token_no):
            self.priority, self.token_no = priority, token_no
    assert sort_key(T(1, 90)) < sort_key(T(2, 1))             # Critical sab se pehle
    assert sort_key(T(2, 50)) < sort_key(T(3, 1))             # High, Medium se pehle
    assert sort_key(T(3, 5)) < sort_key(T(4, 1))              # Medium, Low se pehle (kareeb ke tokens)
    assert sort_key(T(4, 1)) < sort_key(T(3, 15))             # lekin Low bhooka nahi marta (aging)
