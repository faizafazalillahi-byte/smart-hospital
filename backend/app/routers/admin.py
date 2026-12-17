from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_roles
from ..models import Appointment, Department, Doctor, Patient, User
from ..realtime import notify
from ..schemas import DoctorAccountCreate, DoctorOut, StaffCreate, UserOut
from ..security import hash_password
from ..services.scope import doctor_ids_of, own_hospital_id, user_out

router = APIRouter(prefix="/admin", tags=["Admin"])

# Hospital admin sirf apne hospital ke staff aur doctors manage karta hai.


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_staff(data: StaffCreate, db: Session = Depends(get_db),
                 admin: User = Depends(require_roles("admin"))):
    """Hospital admin apne hospital ke liye doctor / reception / admin ka account banata hai."""
    hospital_id = own_hospital_id(admin)
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=400, detail="This email is already registered.")
    user = User(name=data.name, email=email, password_hash=hash_password(data.password),
                role=data.role, hospital_id=hospital_id)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user_out(db, user)


@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), admin: User = Depends(require_roles("admin"))):
    """Apne hospital ke saare staff ki list."""
    hospital_id = own_hospital_id(admin)
    rows = db.scalars(select(User).where(User.hospital_id == hospital_id).order_by(User.id)).all()
    return [user_out(db, u) for u in rows]


@router.post("/doctors", response_model=DoctorOut, status_code=status.HTTP_201_CREATED)
def create_doctor_account(data: DoctorAccountCreate, db: Session = Depends(get_db),
                          admin: User = Depends(require_roles("admin"))):
    """Doctor ka login account aur doctor profile ek saath. Kuch bhi ghalat ho to dono me se kuch nahi banta."""
    from .doctors import check_room_free, doctor_to_out     # yahan import: routers ek dusre par circular na hon

    hospital_id = own_hospital_id(admin)
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=400, detail="This email is already registered.")
    if db.get(Department, data.department_id) is None:
        raise HTTPException(status_code=400, detail="Department not found.")
    if data.room_id is not None:
        check_room_free(db, data.room_id, None, hospital_id)

    user = User(name=data.name, email=email, password_hash=hash_password(data.password),
                role="doctor", hospital_id=hospital_id)
    db.add(user)
    db.flush()
    doctor = Doctor(user_id=user.id, department_id=data.department_id, hospital_id=hospital_id,
                    room_id=data.room_id, avg_consult_minutes=data.avg_consult_minutes,
                    specialization=(data.specialization or None))
    db.add(doctor)
    db.commit()
    db.refresh(doctor)
    notify("doctor", doctor.id)
    return doctor_to_out(db, doctor)


@router.get("/patients")
def hospital_patients(db: Session = Depends(get_db), admin: User = Depends(require_roles("admin"))):
    """Apne hospital me aane wale patients (jinke kabhi tokens bane). Platform ka data nahi."""
    ids = doctor_ids_of(db, own_hospital_id(admin)) or [0]
    patient_ids = db.scalars(select(Appointment.patient_id).where(Appointment.doctor_id.in_(ids)).distinct()).all()
    rows = db.scalars(select(Patient).where(Patient.id.in_(patient_ids or [0])).order_by(Patient.name)).all()
    out = []
    for p in rows:
        visits = db.scalar(select(func.count(Appointment.id)).where(
            Appointment.patient_id == p.id, Appointment.doctor_id.in_(ids))) or 0
        out.append({"id": p.id, "name": p.name, "age": p.age, "gender": p.gender, "phone": p.phone, "visits": visits})
    return out
