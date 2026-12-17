from .conftest import login


ENTRIES = [
    {"name": "Test Clinic Alpha", "city": "Daska", "address": "Road 1", "phone": "0300", "include": True},
    {"name": "Skipped Clinic", "include": False},
]


def test_import_creates_hospital_staff_room_beds_and_demo_doctor(client, db):
    from app.services.hospital_import import import_entries
    summary = import_entries(db, ENTRIES)
    assert summary == {"created": ["Test Clinic Alpha"], "existing": [], "skipped": ["Skipped Clinic"]}
    hospitals = client.get("/hospitals").json()
    assert [h["name"] for h in hospitals] == ["Test Clinic Alpha"]
    assert hospitals[0]["doctors_count"] == 1
    doctors = client.get("/doctors", params={"hospital_id": hospitals[0]["id"]}).json()
    assert doctors[0]["name"] == "Demo Doctor (Test Clinic Alpha)" and len(doctors[0]["schedules"]) == 7
    admin = login(client, "admin.test-clinic-alpha@demo.local", "admin123")
    rooms = client.get("/resources", headers=admin).json()
    assert len([r for r in rooms if r["type"] == "bed"]) == 3 and len([r for r in rooms if r["type"] == "room"]) == 1
    rec = login(client, "reception.test-clinic-alpha@demo.local", "reception123")
    assert client.get("/queue/suggest-doctor", headers=rec).json()[0]["doctor_id"] == doctors[0]["id"]


def test_second_import_does_not_duplicate(client, db):
    from app.services.hospital_import import import_entries
    import_entries(db, ENTRIES)
    again = import_entries(db, ENTRIES)
    assert again["created"] == [] and again["existing"] == ["Test Clinic Alpha"]
    assert len(client.get("/hospitals").json()) == 1
