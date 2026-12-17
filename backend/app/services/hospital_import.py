"""Hospitals ko demo ke liye database me daalta hai.

Har hospital ko ye milta hai: ek hospital row, ek room (OPD Room 1), teen beds, ek admin aur ek reception account,
aur ek DEMO doctor (naam me 'Demo Doctor' likha hota hai, asli doctor nahi). Har din 08:00 se 23:00 tak timing.
Emails aur passwords demo ke liye hain. Asli use se pehle inhein badal dein.
"""
import re
from datetime import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Department, Doctor, DoctorSchedule, Hospital, Resource, User
from ..security import hash_password

DEMO_DEPARTMENT = "General Medicine"


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def import_entries(db: Session, entries: list[dict]) -> dict:
    summary = {"created": [], "existing": [], "skipped": []}
    dept = db.scalar(select(Department).where(Department.name == DEMO_DEPARTMENT))
    if dept is None:
        dept = Department(name=DEMO_DEPARTMENT)
        db.add(dept)
        db.flush()

    for entry in entries:
        name = entry["name"].strip()
        if not entry.get("include", True):
            summary["skipped"].append(name)
            continue
        if db.scalar(select(Hospital).where(Hospital.name == name)):
            summary["existing"].append(name)
            continue

        slug = slugify(name)
        hospital = Hospital(name=name, city=entry.get("city") or "Daska", address=entry.get("address"),
                            phone=entry.get("phone"), is_active=True)
        db.add(hospital)
        db.flush()

        room = Resource(name="OPD Room 1", type="room", status="available", hospital_id=hospital.id)
        db.add(room)
        for i in range(1, 4):
            db.add(Resource(name=f"Bed {i}", type="bed", status="available", hospital_id=hospital.id))
        db.flush()

        db.add(User(name=f"Admin {name}", email=f"admin.{slug}@demo.local", password_hash=hash_password("admin123"),
                    role="admin", hospital_id=hospital.id))
        db.add(User(name=f"Reception {name}", email=f"reception.{slug}@demo.local",
                    password_hash=hash_password("reception123"), role="reception", hospital_id=hospital.id))
        doc_user = User(name=f"Demo Doctor ({name})", email=f"doctor.{slug}@demo.local",
                        password_hash=hash_password("doctor123"), role="doctor", hospital_id=hospital.id)
        db.add(doc_user)
        db.flush()

        doctor = Doctor(user_id=doc_user.id, department_id=dept.id, room_id=room.id, hospital_id=hospital.id,
                        avg_consult_minutes=10)
        db.add(doctor)
        db.flush()
        for day in range(7):
            db.add(DoctorSchedule(doctor_id=doctor.id, day_of_week=day, start_time=time(8, 0),
                                  end_time=time(23, 0), max_patients=30))
        summary["created"].append(name)

    db.commit()
    return summary
