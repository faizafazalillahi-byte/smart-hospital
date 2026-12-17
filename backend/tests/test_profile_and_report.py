import csv
import io
from datetime import date

from .conftest import login, make_hospital, make_user, register_patient, walk_in


def test_patient_profile_view_and_update(client, world):
    me = client.get("/patients/me", headers=world["patient"]).json()
    assert me["name"] == "Online Patient" and me["email"] == "p@t.com"
    r = client.patch("/patients/me", headers=world["patient"], json={"name": "Ayesha Noor", "age": 29, "phone": "03009998877"})
    assert r.status_code == 200 and r.json()["name"] == "Ayesha Noor" and r.json()["age"] == 29
    assert client.get("/auth/me", headers=world["patient"]).json()["name"] == "Ayesha Noor"     # the login name changed too
    assert client.patch("/patients/me", headers=world["patient"], json={"gender": "robot"}).status_code == 422
    assert client.patch("/patients/me", headers=world["patient"], json={"age": 200}).status_code == 422
    assert client.get("/patients/me", headers=world["rec"]).status_code == 403                  # not for staff


def test_doctor_specialization_is_saved_and_shown(client, db, world):
    admin = world["admin"]
    dept = client.post("/departments", json={"name": "Neurology"}, headers=admin).json()
    body = {"name": "Dr Neuro", "email": "neuro@t.com", "password": "pass1234", "department_id": dept["id"],
            "avg_consult_minutes": 12, "specialization": "Stroke and epilepsy"}
    r = client.post("/admin/doctors", json=body, headers=admin)
    assert r.status_code == 201 and r.json()["specialization"] == "Stroke and epilepsy"
    listed = [d for d in client.get("/doctors", params={"department_id": dept["id"]}).json()]
    assert listed[0]["specialization"] == "Stroke and epilepsy"
    assert client.get("/doctors/me/profile", headers=login(client, "neuro@t.com")).json()["specialization"] == "Stroke and epilepsy"


def test_csv_report_has_only_own_hospital_tokens(client, db, world):
    walk_in(client, world, "Pat Alpha", doctor="d1")
    h2 = make_hospital(db, name="Other Clinic")
    make_user(db, "Admin Other", "adminx@t.com", "admin", h2.id)
    admin_other = login(client, "adminx@t.com")
    # hospital B's data is separate
    assert client.get("/analytics/export.csv", headers=world["rec"]).status_code == 403
    r = client.get("/analytics/export.csv", params={"days": 7}, headers=world["admin"])
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "attachment; filename=\"tokens_" in r.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(r.text)))
    assert rows[0][:5] == ["date", "token_no", "doctor", "patient", "age"]
    assert len(rows) == 2 and rows[1][3] == "Pat Alpha" and rows[1][2] == "Dr One"
    other_rows = list(csv.reader(io.StringIO(client.get("/analytics/export.csv", headers=admin_other).text)))
    assert len(other_rows) == 1                                  # only the header, no tokens
    assert client.get("/analytics/export.csv", params={"days": 0}, headers=world["admin"]).status_code == 422
