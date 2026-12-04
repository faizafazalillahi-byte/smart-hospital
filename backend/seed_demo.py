"""Demo data: departments, rooms, 3 doctors (har din ki schedule ke saath). Sirf testing ke liye.
Dobara chalane se duplicate nahi banta, aur purane database me missing din (jaise Sunday) add ho jate hain."""
from datetime import time
from sqlalchemy import select

from app.database import SessionLocal
from app.models import User, Department, Resource, Doctor, DoctorSchedule
from app.security import hash_password

DEPARTMENTS = ["General Medicine", "Cardiology", "Pediatrics", "Orthopedics"]

DOCTORS = [
    # (naam, email, department, room)
    ("Dr. Ahmed Khan", "ahmed@hospital.com", "General Medicine", "OPD Room 1"),
    ("Dr. Sara Malik", "sara@hospital.com", "Cardiology", "OPD Room 2"),
    ("Dr. Bilal Raza", "bilal@hospital.com", "Pediatrics", "OPD Room 3"),
]
DOCTOR_PASSWORD = "doctor123"

# Demo staff (sirf testing ke liye). Asli use me in ke password zaroor badlein ya account hata dein.
STAFF = [
    ("Admin Demo", "admin@hospital.com", "admin123", "admin"),
    ("Reception Sana", "reception@hospital.com", "reception123", "reception"),
]

db = SessionLocal()

for name, email, password, role in STAFF:
    if not db.scalar(select(User).where(User.email == email)):
        db.add(User(name=name, email=email, password_hash=hash_password(password), role=role))
db.commit()

for name in DEPARTMENTS:
    if not db.scalar(select(Department).where(Department.name == name)):
        db.add(Department(name=name))
db.commit()

for _, _, _, room in DOCTORS:
    if not db.scalar(select(Resource).where(Resource.name == room)):
        db.add(Resource(name=room, type="room", status="available"))
for i in range(1, 6):
    bed = f"Bed {i}"
    if not db.scalar(select(Resource).where(Resource.name == bed)):
        db.add(Resource(name=bed, type="bed", status="available"))
db.commit()

for name, email, dept_name, room_name in DOCTORS:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(name=name, email=email, password_hash=hash_password(DOCTOR_PASSWORD), role="doctor")
        db.add(user)
        db.commit()
        db.refresh(user)

    doctor = db.scalar(select(Doctor).where(Doctor.user_id == user.id))
    if doctor is None:
        dept = db.scalar(select(Department).where(Department.name == dept_name))
        room = db.scalar(select(Resource).where(Resource.name == room_name))
        doctor = Doctor(user_id=user.id, department_id=dept.id, room_id=room.id, avg_consult_minutes=10)
        db.add(doctor)
        db.commit()
        db.refresh(doctor)

    # Har din (0=Monday ... 6=Sunday) ki timing. Jo din pehle se hai usay chhuta nahi, sirf missing din add hote hain.
    # Demo ke liye timing jaan boojh kar lambi hai (8 baje se raat 11 baje), taake kisi bhi din/waqt test ho sake.
    existing_days = set(db.scalars(select(DoctorSchedule.day_of_week).where(DoctorSchedule.doctor_id == doctor.id)))
    for day in range(0, 7):
        if day not in existing_days:
            db.add(DoctorSchedule(doctor_id=doctor.id, day_of_week=day,
                                  start_time=time(8, 0), end_time=time(23, 0), max_patients=30))
    db.commit()

print("Demo data ban gaya!")
print()
print("Demo accounts (sirf testing ke liye):")
print("  Doctor    : ahmed@hospital.com / sara@hospital.com / bilal@hospital.com   password:", DOCTOR_PASSWORD)
print("  Reception : reception@hospital.com   password: reception123")
print("  Admin     : admin@hospital.com       password: admin123")
print("  Patient   : website par Register karke khud banayein")
