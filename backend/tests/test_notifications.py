import os
from datetime import date, timedelta

from .conftest import register_patient, walk_in


def book_online(client, patient, doctor_id, day=None):
    r = client.post("/appointments", headers=patient,
                    json={"doctor_id": doctor_id, "appointment_date": str(day or date.today())})
    assert r.status_code == 201, r.text
    return r.json()


def notifs(client, headers):
    return client.get("/notifications", headers=headers).json()


def kinds(client, headers):
    return [n["kind"] for n in notifs(client, headers)]


def test_token_booking_notifies_patient_and_writes_sms_outbox(client, world):
    appt = book_online(client, world["patient"], world["d1"], date.today() + timedelta(days=1))
    items = notifs(client, world["patient"])
    assert [n["kind"] for n in items] == ["token_booked"]
    assert f"Token #{appt['token_no']} is confirmed" in items[0]["message"]
    outbox = open(os.environ["OUTBOX_PATH"], encoding="utf-8").read()
    assert "sms" in outbox and "is confirmed" in outbox


def test_queue_moves_send_your_turn_and_turn_approaching_once(client, world):
    p2 = register_patient(client, "Second", "second@t.com")
    p3 = register_patient(client, "Third", "third@t.com")
    book_online(client, world["patient"], world["d1"])
    book_online(client, p2, world["d1"])
    book_online(client, p3, world["d1"])
    client.post("/queue/call-next", headers=world["doc1"])             # the first one went in
    assert kinds(client, world["patient"])[0] == "your_turn"
    assert "turn_approaching" in kinds(client, p2) and "turn_approaching" in kinds(client, p3)
    msg_p3 = next(n["message"] for n in notifs(client, p3) if n["kind"] == "turn_approaching")
    assert "2 patient(s) ahead" in msg_p3
    # calling next again (after completing the first) does not create a duplicate
    appt_first = client.get("/queue/today", headers=world["doc1"]).json()[0]
    client.post(f"/queue/{appt_first['id']}/complete", headers=world["doc1"])
    client.post("/queue/call-next", headers=world["doc1"])
    assert kinds(client, p2).count("your_turn") == 1
    assert kinds(client, p2).count("turn_approaching") == 1


def test_patient_sees_only_own_and_can_mark_read(client, world):
    other = register_patient(client, "Stranger", "stranger@t.com")
    book_online(client, world["patient"], world["d1"], date.today() + timedelta(days=1))
    assert kinds(client, other) == []
    assert client.get("/notifications/unread-count", headers=world["patient"]).json()["unread"] == 1
    assert client.post("/notifications/read-all", headers=world["patient"]).json()["marked"] == 1
    assert client.get("/notifications/unread-count", headers=world["patient"]).json()["unread"] == 0


def test_doctor_delay_notice_reaches_patients_and_own_staff_only(client, db, world):
    from .conftest import login, make_hospital, make_user
    book_online(client, world["patient"], world["d1"])
    h2 = make_hospital(db, name="Other Clinic")
    make_user(db, "Rec Other", "recx@t.com", "reception", h2.id)
    rec_other = login(client, "recx@t.com")
    # a reception or patient of another hospital cannot post a notice
    body = {"kind": "delay", "message": "Doctor is 30 minutes late today."}
    assert client.post(f"/doctors/{world['d1']}/notice", json=body, headers=rec_other).status_code == 403
    assert client.post(f"/doctors/{world['d1']}/notice", json=body, headers=world["patient"]).status_code == 403
    # their own reception / doctor can
    r = client.post(f"/doctors/{world['d1']}/notice", json=body, headers=world["rec"])
    assert r.status_code == 200 and r.json()["notice"] == "Doctor is 30 minutes late today."
    assert "doctor_delay" in kinds(client, world["patient"])
    assert "doctor_delay" in kinds(client, world["rec"])
    assert client.get("/notifications/unread-count", headers=world["rec"]).json()["unread"] >= 1
    assert "doctor_delay" not in kinds(client, rec_other)                       # not to the other hospital
    assert client.get(f"/doctors/{world['d1']}").json()["notice"] == "Doctor is 30 minutes late today."
    assert client.delete(f"/doctors/{world['d1']}/notice", headers=world["doc1"]).json()["notice"] is None
    assert client.post(f"/doctors/{world['d1']}/notice", json={"kind": "x", "message": "bad kind"},
                       headers=world["doc1"]).status_code == 422


def test_emergency_notice_kind_is_recorded(client, world):
    book_online(client, world["patient"], world["d1"])
    client.post(f"/doctors/{world['d1']}/notice", json={"kind": "emergency", "message": "Emergency case, queue paused."},
                headers=world["doc1"])
    assert "emergency" in kinds(client, world["patient"])


def test_late_arrival_notifies_staff_and_validates(client, world):
    appt = book_online(client, world["patient"], world["d1"])
    other = register_patient(client, "Stranger", "stranger@t.com")
    assert client.post(f"/queue/{appt['id']}/late", json={"minutes": 15}, headers=other).status_code == 403
    assert client.post(f"/queue/{appt['id']}/late", json={"minutes": 2}, headers=world["patient"]).status_code == 422
    r = client.post(f"/queue/{appt['id']}/late", json={"minutes": 15}, headers=world["patient"])
    assert r.status_code == 200 and r.json()["status"] == "waiting"
    late = [n for n in notifs(client, world["rec"]) if n["kind"] == "late_arrival"]
    assert late and "about 15 minute(s) late" in late[0]["message"]
    assert client.get("/queue/my-status", headers=world["patient"]).json()[0]["token_no"] == appt["token_no"]


def test_feedback_only_after_completion_once_and_by_owner(client, world):
    appt = book_online(client, world["patient"], world["d1"])
    body = {"appointment_id": appt["id"], "rating": 5, "comment": "Very polite doctor"}
    assert client.post("/feedback", json=body, headers=world["patient"]).status_code == 400   # not completed yet
    client.post("/queue/call-next", headers=world["doc1"])
    client.post(f"/queue/{appt['id']}/complete", headers=world["doc1"])
    stranger = register_patient(client, "Stranger", "stranger@t.com")
    assert client.post("/feedback", json=body, headers=stranger).status_code == 403
    assert client.post("/feedback", json={**body, "rating": 6}, headers=world["patient"]).status_code == 422
    assert client.post("/feedback", json=body, headers=world["patient"]).status_code == 201
    assert client.post("/feedback", json=body, headers=world["patient"]).status_code == 400  # not again
    assert client.get(f"/feedback/doctor/{world['d1']}").json() == {"doctor_id": world["d1"], "count": 1, "average": 5.0}
    summary = client.get("/feedback/summary", headers=world["admin"]).json()
    assert summary["count"] == 1 and summary["recent_comments"][0]["comment"] == "Very polite doctor"
    assert client.get("/feedback/summary", headers=world["rec"]).status_code == 403
