"""Test ka setup. Har test ka apna khali SQLite database hota hai, asli PostgreSQL ko haath nahi lagta.

Environment variables app import hone SE PEHLE set hone chahiye, isliye ye file sab se upar hai.
"""
import os
import tempfile

_tmp = tempfile.mkdtemp()
# Bina kuch kiye: khali SQLite file. PostgreSQL par chalana ho to TEST_DATABASE_URL do (alag database, jaise smart_hospital_test).
_url = os.getenv("TEST_DATABASE_URL", f"sqlite:///{_tmp}/test.db")
if "test" not in _url.rsplit("/", 1)[-1].lower():
    raise RuntimeError("Hifazat: tests har baar tables mita dete hain. Database ka naam 'test' wala hona chahiye "
                       "(jaise smart_hospital_test), asli smart_hospital par ye nahi chalta.")
os.environ["DATABASE_URL"] = _url
os.environ["OUTBOX_PATH"] = f"{_tmp}/outbox.log"          # SMS/email messages test me yahan likhe jayen
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256"
os.environ["BCRYPT_ROUNDS"] = "4"                                          # tests tez chalen (asal server par 12)
os.environ["WAIT_MODEL_PATH"] = "/nonexistent/wait_time_model.joblib"      # AI model band: formula se test
os.environ["TRIAGE_MODEL_PATH"] = "/nonexistent/triage_model.joblib"        # AI model band: sirf rules se test

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Hospital, User  # noqa: E402
from app.security import hash_password  # noqa: E402

PASSWORD = "pass1234"


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db():
    session = SessionLocal()
    yield session
    session.close()


def make_hospital(db, name="Test Hospital", city="Daska"):
    hospital = Hospital(name=name, city=city)
    db.add(hospital)
    db.commit()
    db.refresh(hospital)
    return hospital


def make_user(db, name, email, role, hospital_id=None):
    user = User(name=name, email=email, password_hash=hash_password(PASSWORD), role=role, hospital_id=hospital_id)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def login(client, email, password=PASSWORD):
    r = client.post("/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def register_patient(client, name, email, age=30):
    r = client.post("/auth/register", json={"name": name, "email": email, "password": PASSWORD, "age": age,
                                            "gender": "male", "phone": "03001234567"})
    assert r.status_code == 201, r.text
    return login(client, email)


@pytest.fixture()
def world(client, db):
    """Ek hospital, uska admin, reception, 2 doctors (har din 00:00-23:59 ki timing) aur ek patient."""
    hospital = make_hospital(db)
    make_user(db, "Admin", "admin@t.com", "admin", hospital.id)
    make_user(db, "Reception", "rec@t.com", "reception", hospital.id)
    d1 = make_user(db, "Dr One", "d1@t.com", "doctor", hospital.id)
    d2 = make_user(db, "Dr Two", "d2@t.com", "doctor", hospital.id)
    admin, rec, doc1, doc2 = (login(client, e) for e in ("admin@t.com", "rec@t.com", "d1@t.com", "d2@t.com"))
    assert client.post("/departments", json={"name": "General"}, headers=admin).status_code == 201
    ids = []
    for user in (d1, d2):
        r = client.post("/doctors", json={"user_id": user.id, "department_id": 1, "avg_consult_minutes": 10},
                        headers=admin)
        assert r.status_code == 201, r.text
        ids.append(r.json()["id"])
        for day in range(7):
            client.post(f"/doctors/{ids[-1]}/schedules", headers=admin,
                        json={"day_of_week": day, "start_time": "00:00", "end_time": "23:59", "max_patients": 50})
    patient = register_patient(client, "Online Patient", "p@t.com")
    return dict(admin=admin, rec=rec, doc1=doc1, doc2=doc2, patient=patient, d1=ids[0], d2=ids[1])


def walk_in(client, w, name="Walk In", age=40, doctor="d1"):
    r = client.post("/appointments/walkin", headers=w["rec"],
                    json={"name": name, "age": age, "gender": "male", "phone": "03001234567", "doctor_id": w[doctor]})
    assert r.status_code == 201, r.text
    return r.json()


NORMAL = dict(heart_rate=80, bp_systolic=120, bp_diastolic=78, temperature=36.8, spo2=98, pain_level=2, symptoms=[])
CRITICAL = dict(heart_rate=135, bp_systolic=78, bp_diastolic=50, temperature=38.2, spo2=82, pain_level=8,
                symptoms=["shortness_of_breath"])
