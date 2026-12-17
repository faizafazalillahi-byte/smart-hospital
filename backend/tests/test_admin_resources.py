import os
import time
from datetime import date

import pytest

from .conftest import CRITICAL, PASSWORD, NORMAL, login, register_patient, walk_in


def make(client, w, name, kind):
    r = client.post("/resources", json={"name": name, "type": kind}, headers=w["admin"])
    assert r.status_code == 201, r.text
    return r.json()


# ---------------- rooms aur beds ----------------
def test_only_admin_manages_resources(client, world):
    body = {"name": "Bed 1", "type": "bed"}
    assert client.post("/resources", json=body, headers=world["rec"]).status_code == 403
    assert client.post("/resources", json=body, headers=world["patient"]).status_code == 403
    assert client.get("/resources", headers=world["patient"]).status_code == 403
    assert client.post("/resources", json=body, headers=world["admin"]).status_code == 201
    assert client.post("/resources", json={"name": "bed 1", "type": "bed"}, headers=world["admin"]).status_code == 400
    assert client.post("/resources", json={"name": "Bed 1", "type": "room"}, headers=world["admin"]).status_code == 201
    assert len(client.get("/resources", headers=world["rec"]).json()) == 2


def test_bed_assign_release_flow(client, world):
    bed, bed2 = make(client, world, "Bed 1", "bed"), make(client, world, "Bed 2", "bed")
    a, b = walk_in(client, world, "First"), walk_in(client, world, "Second")
    r = client.post(f"/resources/{bed['id']}/assign", json={"appointment_id": a["id"]}, headers=world["rec"])
    assert r.status_code == 200 and r.json()["status"] == "occupied" and r.json()["patient"]["token_no"] == a["token_no"]
    # bed already occupied / patient already has a bed
    assert client.post(f"/resources/{bed['id']}/assign", json={"appointment_id": b["id"]}, headers=world["rec"]).status_code == 400
    assert client.post(f"/resources/{bed2['id']}/assign", json={"appointment_id": a["id"]}, headers=world["rec"]).status_code == 400
    assert client.get("/resources/suggest-bed", headers=world["rec"]).json()["id"] == bed2["id"]
    # an occupied bed cannot go to maintenance, and cannot be deleted
    assert client.patch(f"/resources/{bed['id']}", json={"status": "maintenance"}, headers=world["admin"]).status_code == 400
    assert client.delete(f"/resources/{bed['id']}", headers=world["admin"]).status_code == 400
    released = client.post(f"/resources/{bed['id']}/release", headers=world["rec"]).json()
    assert released["status"] == "available" and released["patient"] is None
    assert client.post(f"/resources/{bed['id']}/release", headers=world["rec"]).status_code == 400
    # with history: no delete; without history: delete is fine
    assert client.delete(f"/resources/{bed['id']}", headers=world["admin"]).status_code == 400
    assert client.delete(f"/resources/{bed2['id']}", headers=world["admin"]).status_code == 204


def test_bed_rules(client, world):
    bed = make(client, world, "Bed 1", "bed")
    room = make(client, world, "Room 1", "room")
    appt = walk_in(client, world)
    assert client.post(f"/resources/{room['id']}/assign", json={"appointment_id": appt["id"]}, headers=world["rec"]).status_code == 400
    assert client.post(f"/resources/{bed['id']}/assign", json={"appointment_id": 9999}, headers=world["rec"]).status_code == 404
    assert client.post(f"/resources/{bed['id']}/assign", json={"appointment_id": appt["id"]}, headers=world["doc2"]).status_code == 403
    client.patch(f"/resources/{bed['id']}", json={"status": "maintenance"}, headers=world["admin"])
    assert client.post(f"/resources/{bed['id']}/assign", json={"appointment_id": appt["id"]}, headers=world["rec"]).status_code == 400
    assert client.get("/resources/suggest-bed", headers=world["rec"]).status_code == 404         # none is free
    client.patch(f"/resources/{bed['id']}", json={"status": "available"}, headers=world["admin"])
    assert client.post(f"/resources/{bed['id']}/assign", json={"appointment_id": appt["id"]}, headers=world["doc1"]).status_code == 200
    client.post("/queue/call-next", headers=world["doc1"])
    client.post(f"/queue/{appt['id']}/complete", headers=world["doc1"])
    other = walk_in(client, world, "Other")
    client.post(f"/resources/{bed['id']}/release", headers=world["doc1"])
    done_bed = make(client, world, "Bed 2", "bed")
    # a patient whose consultation is complete cannot get a bed
    assert client.post(f"/resources/{done_bed['id']}/assign", json={"appointment_id": appt["id"]}, headers=world["rec"]).status_code == 400
    assert client.post(f"/resources/{done_bed['id']}/assign", json={"appointment_id": other["id"]}, headers=world["rec"]).status_code == 200


# ---------------- doctor management ----------------
def test_room_belongs_to_one_doctor(client, world):
    room = make(client, world, "OPD Room 1", "room")
    r = client.patch(f"/doctors/{world['d1']}", json={"room_id": room["id"]}, headers=world["admin"])
    assert r.status_code == 200 and r.json()["room_name"] == "OPD Room 1"
    assert client.patch(f"/doctors/{world['d2']}", json={"room_id": room["id"]}, headers=world["admin"]).status_code == 400
    assert client.get("/resources", headers=world["rec"]).json()[0]["doctor_name"] == "Dr One"
    assert client.delete(f"/resources/{room['id']}", headers=world["admin"]).status_code == 400       # the doctor has it
    r = client.patch(f"/doctors/{world['d1']}", json={"room_id": None}, headers=world["admin"])
    assert r.json()["room_name"] is None
    assert client.patch(f"/doctors/{world['d2']}", json={"room_id": room["id"]}, headers=world["admin"]).status_code == 200


def test_doctor_update_rules(client, world):
    assert client.patch(f"/doctors/{world['d1']}", json={"avg_consult_minutes": 20}, headers=world["doc1"]).status_code == 403
    assert client.patch(f"/doctors/{world['d1']}", json={"avg_consult_minutes": 0}, headers=world["admin"]).status_code == 422
    assert client.patch(f"/doctors/{world['d1']}", json={"department_id": 99}, headers=world["admin"]).status_code == 400
    assert client.patch(f"/doctors/{world['d1']}", json={"room_id": 99}, headers=world["admin"]).status_code == 400
    assert client.patch(f"/doctors/{world['d1']}", json={"avg_consult_minutes": 20}, headers=world["admin"]).json()["avg_consult_minutes"] == 20
    # shows up in the new average formula's estimate
    walk_in(client, world, "One"), walk_in(client, world, "Two")
    rows = [e for e in client.get("/queue/today", headers=world["doc1"]).json() if e["status"] == "waiting"]
    assert rows[1]["est_wait_minutes"] == 20 and rows[1]["est_method"] == "formula"


def test_create_doctor_account_is_all_or_nothing(client, world, db):
    from app.models import Doctor, User
    body = {"name": "Dr New", "email": "New@T.com", "password": PASSWORD, "department_id": 1, "avg_consult_minutes": 12}
    r = client.post("/admin/doctors", json=body, headers=world["admin"])
    assert r.status_code == 201 and r.json()["name"] == "Dr New" and r.json()["department_name"] == "General"
    assert login(client, "new@t.com")                                       # the new doctor can log in
    assert client.get("/doctors/me/profile", headers=login(client, "new@t.com")).status_code == 200
    users_before = db.query(User).count()
    assert client.post("/admin/doctors", json={**body, "email": "x@t.com", "department_id": 99}, headers=world["admin"]).status_code == 400
    assert client.post("/admin/doctors", json=body, headers=world["admin"]).status_code == 400          # email dobara
    assert client.post("/admin/doctors", json={**body, "email": "y@t.com"}, headers=world["rec"]).status_code == 403
    db.expire_all()
    assert db.query(User).count() == users_before                           # no incomplete account was created


# ---------------- doctor suggestion for reception ----------------
def test_suggest_doctor_prefers_shortest_wait(client, world):
    walk_in(client, world, "Pat A"), walk_in(client, world, "Pat B"), walk_in(client, world, "Pat C")     # all to Dr One
    rows = client.get("/queue/suggest-doctor", headers=world["rec"]).json()
    assert [r["doctor_id"] for r in rows] == [world["d2"], world["d1"]]
    assert rows[0]["recommended"] and not rows[1]["recommended"]
    assert rows[0]["est_wait_minutes"] < rows[1]["est_wait_minutes"] and rows[1]["waiting_count"] == 3
    client.patch(f"/doctors/{world['d2']}/availability", json={"is_available": False}, headers=world["doc2"])
    rows = client.get("/queue/suggest-doctor", headers=world["rec"]).json()
    assert rows[0]["doctor_id"] == world["d1"] and rows[0]["recommended"]                       # chutti wala peeche
    assert rows[1]["can_book"] is False
    assert client.get("/queue/suggest-doctor", headers=world["patient"]).status_code == 403
    assert client.get("/queue/suggest-doctor", params={"department_id": 99}, headers=world["rec"]).json() == []


# ---------------- analytics ----------------
def test_analytics_overview(client, world):
    admin = world["admin"]
    assert client.get("/analytics/overview", headers=world["rec"]).status_code == 403
    assert client.get("/analytics/overview", headers=world["patient"]).status_code == 403
    assert client.get("/analytics/overview", params={"days": 0}, headers=admin).status_code == 422

    first, second, third = (walk_in(client, world, f"Pat {i}") for i in range(3))
    client.post("/queue/call-next", headers=world["doc1"])
    client.post(f"/queue/{first['id']}/complete", headers=world["doc1"])
    client.post(f"/queue/{second['id']}/no-show", headers=world["rec"])
    client.post(f"/appointments/{third['id']}/cancel", headers=world["rec"])
    online = client.post("/appointments", headers=world["patient"],
                         json={"doctor_id": world["d2"], "appointment_date": str(date.today())}).json()
    client.post("/triage", json={"appointment_id": online["id"], **CRITICAL}, headers=world["rec"])
    client.post(f"/triage/{online['id']}/override", json={"priority": 2, "reason": "Doctor ne dekha"}, headers=world["doc2"])
    bed = make(client, world, "Bed 1", "bed")
    client.post(f"/resources/{bed['id']}/assign", json={"appointment_id": online["id"]}, headers=world["rec"])
    make(client, world, "Room 1", "room")

    data = client.get("/analytics/overview", params={"days": 7}, headers=admin).json()
    k = data["kpis"]
    assert (k["total"], k["completed"], k["no_show"], k["cancelled"], k["waiting"]) == (3, 1, 1, 1, 1)
    assert (k["walkin"], k["online"]) == (2, 1)
    assert data["avg_consult_minutes"] is not None and data["avg_consult_minutes"] < 1
    assert data["avg_walkin_wait_minutes"] is not None and 0 <= data["avg_walkin_wait_minutes"] < 2
    assert len(data["per_day"]) == 7 and data["per_day"][-1] == {"date": str(date.today()), "total": 3,
                                                                  "completed": 1, "no_show": 1, "walkin": 2}
    assert len(data["hourly"]) == 24 and sum(h["count"] for h in data["hourly"]) == 1
    assert {d["name"] for d in data["doctors"]} == {"Dr One", "Dr Two"}
    d1 = next(d for d in data["doctors"] if d["name"] == "Dr One")
    assert d1["completed"] == 1 and d1["utilization_pct"] is not None
    mix = data["priority_mix"]
    assert mix["High"] == 1 and mix["Untriaged"] == 2                         # High after the override, the other 2 untriaged
    o = data["triage_oversight"]
    assert (o["assessments"], o["overrides"], o["upgraded"], o["downgraded"]) == (1, 1, 0, 1)   # Critical to High: less urgent
    assert o["override_rate_pct"] == 100.0
    assert data["resources"]["beds"] == {"total": 1, "available": 0, "occupied": 1, "maintenance": 0}
    assert data["resources"]["rooms"]["total"] == 1
    assert set(data["ai"]) == {"wait_model", "triage_model"}


@pytest.mark.skipif(not hasattr(time, "tzset"), reason="time.tzset is only available on Linux/Mac")
def test_walkin_wait_is_correct_in_a_non_utc_timezone(client, world):
    """Even if the server local time differs from UTC (such as Pakistan UTC+5), the walk-in wait must be correct."""
    old = os.environ.get("TZ")
    os.environ["TZ"] = "Asia/Karachi"
    time.tzset()
    try:
        walk_in(client, world, "Pat")
        client.post("/queue/call-next", headers=world["doc1"])
        data = client.get("/analytics/overview", headers=world["admin"]).json()
        assert data["avg_walkin_wait_minutes"] is not None and 0 <= data["avg_walkin_wait_minutes"] < 2
    finally:
        if old is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = old
        time.tzset()
