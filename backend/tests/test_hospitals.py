from datetime import date, timedelta

from .conftest import NORMAL, login, make_hospital, make_user, register_patient, walk_in


def second_hospital(client, db, world):
    """Second hospital: its admin, reception and doctor (same department as in the world fixture)."""
    h2 = make_hospital(db, name="City Hospital", city="Daska")
    make_user(db, "Admin B", "adminb@t.com", "admin", h2.id)
    make_user(db, "Reception B", "recb@t.com", "reception", h2.id)
    dr = make_user(db, "Dr B", "drb@t.com", "doctor", h2.id)
    admin_b = login(client, "adminb@t.com")
    rec_b = login(client, "recb@t.com")
    r = client.post("/doctors", headers=admin_b,
                    json={"user_id": dr.id, "department_id": 1, "avg_consult_minutes": 10})
    assert r.status_code == 201, r.text
    doc_b = r.json()["id"]
    for day in range(7):
        client.post(f"/doctors/{doc_b}/schedules", headers=admin_b,
                    json={"day_of_week": day, "start_time": "00:00", "end_time": "23:59", "max_patients": 50})
    return dict(h2=h2, admin_b=admin_b, rec_b=rec_b, doc_b=doc_b, doc_b_user=dr)


def test_every_doctor_and_hospital_is_linked(client, world, db):
    listed = client.get("/doctors").json()
    assert all(d["hospital_name"] == "Test Hospital" for d in listed)
    assert client.get("/hospitals").json()[0]["doctors_count"] == 2


def test_admin_cannot_touch_another_hospitals_doctor_room_or_beds(client, db, world):
    b = second_hospital(client, db, world)
    # room aur bed hospital A me banao
    room = client.post("/resources", json={"name": "A Room", "type": "room"}, headers=world["admin"]).json()
    bed = client.post("/resources", json={"name": "A Bed", "type": "bed"}, headers=world["admin"]).json()
    # hospital B's admin cannot change hospital A's doctor
    assert client.patch(f"/doctors/{world['d1']}", json={"avg_consult_minutes": 30}, headers=b["admin_b"]).status_code == 403
    assert client.patch(f"/doctors/{world['d1']}", json={"room_id": room["id"]}, headers=b["admin_b"]).status_code == 403
    assert client.post(f"/doctors/{world['d1']}/schedules", headers=b["admin_b"],
                       json={"day_of_week": 1, "start_time": "09:00", "end_time": "10:00"}).status_code == 403
    # A's items do not show in the room/bed list
    names_b = [r["name"] for r in client.get("/resources", headers=b["admin_b"]).json()]
    assert "A Room" not in names_b and "A Bed" not in names_b
    # hospital B's room cannot be given to A's doctor
    room_b = client.post("/resources", json={"name": "B Room", "type": "room"}, headers=b["admin_b"]).json()
    assert client.patch(f"/doctors/{world['d1']}", json={"room_id": room_b["id"]}, headers=world["admin"]).status_code == 400
    # A's bed cannot be given by B's reception
    appt = walk_in(client, world, "A Patient")
    assert client.post(f"/resources/{bed['id']}/assign", json={"appointment_id": appt["id"]},
                       headers=b["rec_b"]).status_code == 403
    assert client.post(f"/resources/{bed['id']}/release", headers=b["rec_b"]).status_code == 403  # the scope is checked first
    assert client.patch(f"/resources/{bed['id']}", json={"status": "maintenance"}, headers=b["admin_b"]).status_code == 403


def test_reception_and_queue_are_scoped(client, db, world):
    b = second_hospital(client, db, world)
    appt = walk_in(client, world, "A Patient", doctor="d1")
    # hospital B's reception cannot create a walk-in for A's doctor
    body = {"name": "Stranger", "age": 40, "gender": "male", "phone": "03001234567", "doctor_id": world["d1"]}
    assert client.post("/appointments/walkin", json=body, headers=b["rec_b"]).status_code == 403
    # A's queue is not visible to B
    assert client.get(f"/queue/doctor/{world['d1']}/entries", headers=b["rec_b"]).status_code == 403
    assert client.get("/queue/suggest-doctor", headers=b["rec_b"]).json()[0]["doctor_id"] == b["doc_b"]
    ids_b = {d["doctor_id"] for d in client.get("/queue/suggest-doctor", headers=b["rec_b"]).json()}
    assert ids_b == {b["doc_b"]}
    # B's reception cannot cancel A's token, and A's reception cannot cancel B's token
    assert client.post(f"/appointments/{appt['id']}/cancel", headers=b["rec_b"]).status_code == 403
    list_b = client.get("/appointments", headers=b["rec_b"]).json()
    assert all(a["doctor_id"] == b["doc_b"] for a in list_b)
    # triage bhi scoped
    assert client.post("/triage", json={"appointment_id": appt["id"], **NORMAL}, headers=b["rec_b"]).status_code == 403


def test_analytics_show_only_own_hospital(client, db, world):
    b = second_hospital(client, db, world)
    walk_in(client, world, "A One", doctor="d1")
    walk_in(client, world, "A Two", doctor="d2")
    a_data = client.get("/analytics/overview", headers=world["admin"]).json()
    b_data = client.get("/analytics/overview", headers=b["admin_b"]).json()
    assert a_data["kpis"]["total"] == 2 and b_data["kpis"]["total"] == 0
    assert {d["name"] for d in a_data["doctors"]} == {"Dr One", "Dr Two"}
    assert {d["name"] for d in b_data["doctors"]} == {"Dr B"}


def test_patient_books_in_any_active_hospital_and_closed_hospital_refuses(client, db, world):
    b = second_hospital(client, db, world)
    tomorrow = str(date.today() + timedelta(days=1))
    patient = world["patient"]
    assert client.post("/appointments", json={"doctor_id": b["doc_b"], "appointment_date": tomorrow},
                       headers=patient).status_code == 201
    # close hospital B (like a platform admin: directly in the database)
    from app.models import Hospital
    h = db.get(Hospital, b["h2"].id)
    h.is_active = False
    db.commit()
    other = register_patient(client, "Second", "second@t.com")
    slots = client.get(f"/doctors/{b['doc_b']}/slots", params={"date": tomorrow}).json()
    assert slots["can_book"] is False and "not accepting bookings" in slots["message"]
    assert client.post("/appointments", json={"doctor_id": b["doc_b"], "appointment_date": tomorrow},
                       headers=other).status_code == 400
    # doctors of a closed hospital do not appear in the public list
    names = [d["name"] for d in client.get("/doctors").json()]
    assert "Dr B" not in names and "Dr One" in names


def test_platform_super_admin_creates_hospitals_and_admins(client, db, world):
    make_user(db, "Platform", "super@t.com", "super_admin")
    sup = login(client, "super@t.com")
    # hospital admin / reception are not for the super admin's tasks
    assert client.post("/hospitals", json={"name": "New Hospital", "city": "Daska"}, headers=world["admin"]).status_code == 403
    r = client.post("/hospitals", json={"name": "New Hospital", "city": "Daska", "phone": "0300"}, headers=sup)
    assert r.status_code == 201 and r.json()["name"] == "New Hospital"
    hid = r.json()["id"]
    assert client.post("/hospitals", json={"name": "new hospital", "city": "Daska"}, headers=sup).status_code == 400
    r = client.post(f"/hospitals/{hid}/admins", headers=sup,
                    json={"name": "Admin New", "email": "adminnew@t.com", "password": "pass1234"})
    assert r.status_code == 201 and r.json()["hospital_id"] == hid and r.json()["role"] == "admin"
    new_admin = login(client, "adminnew@t.com")
    me = client.get("/auth/me", headers=new_admin).json()
    assert me["hospital_name"] == "New Hospital"
    # the new admin can create doctors in their own hospital, not in A
    assert client.get("/admin/users", headers=new_admin).json()[0]["email"] == "adminnew@t.com"
    assert all(u["email"] != "admin@t.com" for u in client.get("/admin/users", headers=new_admin).json())
    overview = client.get("/hospitals/overview", headers=sup).json()
    assert {h["name"] for h in overview} == {"Test Hospital", "New Hospital"}
    # a hospital admin cannot see the platform overview
    assert client.get("/hospitals/overview", headers=world["admin"]).status_code == 403


def test_deactivated_hospital_is_hidden_from_patient_list(client, db, world):
    make_user(db, "Platform", "super@t.com", "super_admin")
    sup = login(client, "super@t.com")
    hid = client.get("/hospitals").json()[0]["id"]
    assert client.patch(f"/hospitals/{hid}", json={"is_active": False}, headers=sup).json()["is_active"] is False
    assert client.get("/hospitals").json() == []
    assert client.get("/doctors").json() == []


def test_admin_list_users_is_only_own_hospital(client, db, world):
    b = second_hospital(client, db, world)
    emails = {u["email"] for u in client.get("/admin/users", headers=b["admin_b"]).json()}
    assert "admin@t.com" not in emails and "adminb@t.com" in emails
