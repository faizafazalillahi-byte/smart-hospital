from datetime import date, timedelta

from .conftest import register_patient, walk_in


def book(client, headers, doctor_id, day):
    return client.post("/appointments", json={"doctor_id": doctor_id, "appointment_date": str(day)}, headers=headers)


def test_public_doctor_list_and_slots(client, world):
    doctors = client.get("/doctors").json()
    assert len(doctors) == 2 and doctors[0]["department_name"] == "General"
    slots = client.get(f"/doctors/{world['d1']}/slots", params={"date": str(date.today() + timedelta(days=1))}).json()
    assert slots["can_book"] and slots["remaining"] == 50


def test_token_numbers_increase_and_duplicates_blocked(client, world):
    tomorrow = date.today() + timedelta(days=1)
    first = book(client, world["patient"], world["d1"], tomorrow)
    assert first.status_code == 201 and first.json()["token_no"] == 1
    assert book(client, world["patient"], world["d1"], tomorrow).status_code == 400          # dobara nahi
    other = register_patient(client, "Second Patient", "p2@t.com")
    assert book(client, other, world["d1"], tomorrow).json()["token_no"] == 2


def test_booking_date_rules(client, world):
    assert book(client, world["patient"], world["d1"], date.today() - timedelta(days=1)).status_code == 400
    assert book(client, world["patient"], world["d1"], date.today() + timedelta(days=30)).status_code == 400


def test_doctor_on_leave_cannot_be_booked(client, world):
    r = client.patch(f"/doctors/{world['d1']}/availability", json={"is_available": False}, headers=world["doc1"])
    assert r.status_code == 200
    assert book(client, world["patient"], world["d1"], date.today() + timedelta(days=1)).status_code == 400


def test_capacity_limit(client, world):
    day = date.today() + timedelta(days=2)
    # 2 tokens ki hadd wali nayi schedule se pehle purani hata dein
    doctor = client.get(f"/doctors/{world['d2']}").json()
    for s in doctor["schedules"]:
        if s["day_of_week"] == day.weekday():
            client.delete(f"/doctors/schedules/{s['id']}", headers=world["admin"])
    client.post(f"/doctors/{world['d2']}/schedules", headers=world["admin"],
                json={"day_of_week": day.weekday(), "start_time": "09:00", "end_time": "17:00", "max_patients": 2})
    for i in range(2):
        assert book(client, register_patient(client, f"P{i}", f"cap{i}@t.com"), world["d2"], day).status_code == 201
    assert book(client, register_patient(client, "Late", "late@t.com"), world["d2"], day).status_code == 400


def test_cancel_only_own_token_and_token_not_reused(client, world):
    tomorrow = date.today() + timedelta(days=1)
    mine = book(client, world["patient"], world["d1"], tomorrow).json()
    stranger = register_patient(client, "Stranger", "s@t.com")
    assert client.post(f"/appointments/{mine['id']}/cancel", headers=stranger).status_code == 403
    assert client.post(f"/appointments/{mine['id']}/cancel", headers=world["patient"]).json()["status"] == "cancelled"
    assert client.post(f"/appointments/{mine['id']}/cancel", headers=world["patient"]).status_code == 400
    assert book(client, stranger, world["d1"], tomorrow).json()["token_no"] == 2         # 1 dobara use nahi hua


def test_walkin_only_for_staff_and_only_today(client, world):
    ok = walk_in(client, world)
    assert ok["source"] == "walkin" and ok["appointment_date"] == str(date.today())
    body = {"name": "Walk Two", "age": 30, "gender": "male", "phone": "03001234567", "doctor_id": world["d1"]}
    assert client.post("/appointments/walkin", json=body, headers=world["patient"]).status_code == 403
