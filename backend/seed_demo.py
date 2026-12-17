"""Demo data: 2 hospitals (har ek ke apne doctors, rooms, beds, admin, reception) aur ek platform admin.
Sirf testing/demo ke liye. Dobara chalane se duplicate nahi banta, aur purane database ko bhi theek kar deta hai.

Demo hospitals ke naam sirf placeholder hain (asli hospitals ke naam nahi).
"""
from datetime import time

from sqlalchemy import select

from app.database import SessionLocal
from app.migrate import ensure_schema
from app.database import engine
from app.models import Department, Doctor, DoctorSchedule, Hospital, Resource, User
from app.security import hash_password

HOSPITAL_A = "Demo Hospital Daska"
HOSPITAL_B = "Demo Clinic Daska"
DOCTOR_PASSWORD = "doctor123"

DEPARTMENTS = ["General Medicine", "Cardiology", "Pediatrics", "Orthopedics"]

# (naam, email, department, room, hospital) — hospital "A" ya "B"
DOCTORS = [
    ("Dr. Ahmed Khan", "ahmed@hospital.com", "General Medicine", "OPD Room 1", "A"),
    ("Dr. Sara Malik", "sara@hospital.com", "Cardiology", "OPD Room 2", "A"),
    ("Dr. Bilal Raza", "bilal@hospital.com", "Pediatrics", "OPD Room 3", "A"),
    ("Dr. Hina Javed", "hina@clinic.com", "Orthopedics", "OPD Room 1", "B"),
]

STAFF = [  # (naam, email, password, role, hospital)
    ("Admin Demo", "admin@hospital.com", "admin123", "admin", "A"),
    ("Reception Sana", "reception@hospital.com", "reception123", "reception", "A"),
    ("Clinic Admin", "admin@clinic.com", "admin123", "admin", "B"),
    ("Clinic Reception", "reception@clinic.com", "reception123", "reception", "B"),
    ("Platform Admin", "platform@hospital.com", "platform123", "super_admin", None),
]

BEDS = {"A": 5, "B": 2}
ROOMS = {"A": ["OPD Room 1", "OPD Room 2", "OPD Room 3"], "B": ["OPD Room 1"]}

db = SessionLocal()
ensure_schema(engine)   # purane database me nayi columns (ye khud tables bhi banata hai)

# ---- hospitals ----
first = db.scalar(select(Hospital).order_by(Hospital.id).limit(1))
if first is None:
    first = Hospital(name=HOSPITAL_A, city="Daska", is_active=True)
    db.add(first)
    db.commit()
elif first.name == "Main Hospital":
    first.name = HOSPITAL_A
    db.commit()
hospital = {"A": first}
if (h := db.scalar(select(Hospital).where(Hospital.name == HOSPITAL_B))) is None:
    h = Hospital(name=HOSPITAL_B, city="Daska", is_active=True)
    db.add(h)
    db.commit()
hospital["B"] = h

# ---- departments (sab hospitals me ek jaise) ----
for name in DEPARTMENTS:
    if not db.scalar(select(Department).where(Department.name == name)):
        db.add(Department(name=name))
db.commit()

# ---- rooms aur beds (har hospital ke apne) ----
for key, hosp in hospital.items():
    for room in ROOMS[key]:
        if not db.scalar(select(Resource).where(Resource.name == room, Resource.type == "room", Resource.hospital_id == hosp.id)):
            db.add(Resource(name=room, type="room", status="available", hospital_id=hosp.id))
    for i in range(1, BEDS[key] + 1):
        if not db.scalar(select(Resource).where(Resource.name == f"Bed {i}", Resource.type == "bed", Resource.hospital_id == hosp.id)):
            db.add(Resource(name=f"Bed {i}", type="bed", status="available", hospital_id=hosp.id))
db.commit()

# ---- staff aur super admin ----
for name, email, password, role, key in STAFF:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        db.add(User(name=name, email=email, password_hash=hash_password(password), role=role,
                    hospital_id=hospital[key].id if key else None))
    elif key and user.hospital_id is None:
        user.hospital_id = hospital[key].id
db.commit()

# ---- doctors aur unki timing ----
for name, email, dept_name, room_name, key in DOCTORS:
    hosp = hospital[key]
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(name=name, email=email, password_hash=hash_password(DOCTOR_PASSWORD), role="doctor", hospital_id=hosp.id)
        db.add(user)
        db.commit()
        db.refresh(user)
    elif user.hospital_id is None:
        user.hospital_id = hosp.id
        db.commit()

    doctor = db.scalar(select(Doctor).where(Doctor.user_id == user.id))
    if doctor is None:
        dept = db.scalar(select(Department).where(Department.name == dept_name))
        room = db.scalar(select(Resource).where(Resource.name == room_name, Resource.type == "room", Resource.hospital_id == hosp.id))
        doctor = Doctor(user_id=user.id, department_id=dept.id, room_id=room.id, hospital_id=hosp.id, avg_consult_minutes=10)
        db.add(doctor)
        db.commit()
        db.refresh(doctor)
    elif doctor.hospital_id is None:
        doctor.hospital_id = hosp.id
        db.commit()

    # Har din (0=Monday ... 6=Sunday). Jo din pehle se hai usay chhuta nahi. Demo ke liye timing lambi hai.
    existing_days = set(db.scalars(select(DoctorSchedule.day_of_week).where(DoctorSchedule.doctor_id == doctor.id)))
    for day in range(0, 7):
        if day not in existing_days:
            db.add(DoctorSchedule(doctor_id=doctor.id, day_of_week=day, start_time=time(8, 0),
                                  end_time=time(23, 0), max_patients=30))
    db.commit()

print("Demo data ban gaya!")
print()
print("Hospitals:", HOSPITAL_A, "|", HOSPITAL_B)
print("Accounts (sirf demo ke liye):")
print("  Platform admin (sab hospitals): platform@hospital.com / platform123")
print(f"  {HOSPITAL_A}: admin@hospital.com / admin123, reception@hospital.com / reception123")
print(f"  {HOSPITAL_B}: admin@clinic.com / admin123, reception@clinic.com / reception123")
print("  Doctors: ahmed@, sara@, bilal@hospital.com (" + HOSPITAL_A + "), hina@clinic.com (" + HOSPITAL_B + ")")
print("  Doctor password:", DOCTOR_PASSWORD)
print("  Patient: website par Register karke khud banayein")
