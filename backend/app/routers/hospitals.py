from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_roles
from ..models import Appointment, Doctor, Hospital, Resource, User
from ..realtime import notify
from ..schemas import HospitalAdminCreate, HospitalCreate, HospitalOut, HospitalUpdate, UserOut
from ..security import hash_password
from ..services.scope import user_out

router = APIRouter(prefix="/hospitals", tags=["Hospitals"])


def hospital_out(db: Session, h: Hospital) -> HospitalOut:
    count = db.scalar(select(func.count(Doctor.id)).where(Doctor.hospital_id == h.id)) or 0
    return HospitalOut(id=h.id, name=h.name, city=h.city, address=h.address, phone=h.phone,
                       is_active=h.is_active, doctors_count=count)


def get_hospital_or_404(db: Session, hospital_id: int) -> Hospital:
    hospital = db.get(Hospital, hospital_id)
    if hospital is None:
        raise HTTPException(status_code=404, detail="Hospital not found.")
    return hospital


@router.get("", response_model=list[HospitalOut])
def list_hospitals(db: Session = Depends(get_db)):
    """Active hospitals (public): the patient chooses a hospital first."""
    rows = db.scalars(select(Hospital).where(Hospital.is_active.is_(True)).order_by(Hospital.name)).all()
    return [hospital_out(db, h) for h in rows]


@router.get("/manage", response_model=list[HospitalOut])
def list_all_hospitals(db: Session = Depends(get_db), _super: User = Depends(require_roles("super_admin"))):
    """All hospitals for the platform admin (including closed ones)."""
    return [hospital_out(db, h) for h in db.scalars(select(Hospital).order_by(Hospital.name)).all()]


@router.get("/overview")
def platform_overview(db: Session = Depends(get_db), _super: User = Depends(require_roles("super_admin"))):
    """Summary of each hospital: doctors, staff, beds and today's tokens."""
    today, out = date.today(), []
    for h in db.scalars(select(Hospital).order_by(Hospital.name)).all():
        doctor_ids = list(db.scalars(select(Doctor.id).where(Doctor.hospital_id == h.id)))
        todays = db.scalars(select(Appointment).where(Appointment.appointment_date == today,
                                                      Appointment.doctor_id.in_(doctor_ids or [0]),
                                                      Appointment.status != "cancelled")).all()
        beds = db.scalars(select(Resource).where(Resource.hospital_id == h.id, Resource.type == "bed")).all()
        admins = db.scalars(select(User).where(User.hospital_id == h.id, User.role == "admin").order_by(User.id)).all()
        out.append({
            "id": h.id, "name": h.name, "city": h.city, "is_active": h.is_active,
            "doctors": len(doctor_ids),
            "staff": db.scalar(select(func.count(User.id)).where(User.hospital_id == h.id)) or 0,
            "beds_total": len(beds), "beds_free": sum(b.status == "available" for b in beds),
            "tokens_today": len(todays), "completed_today": sum(a.status == "completed" for a in todays),
            "waiting_now": sum(a.status in ("waiting", "in_consultation") for a in todays),
            "admins": [{"name": a.name, "email": a.email} for a in admins],
        })
    return out


@router.post("", response_model=HospitalOut, status_code=status.HTTP_201_CREATED)
def create_hospital(data: HospitalCreate, db: Session = Depends(get_db), _super: User = Depends(require_roles("super_admin"))):
    name = data.name.strip()
    if db.scalar(select(Hospital).where(func.lower(Hospital.name) == name.lower())):
        raise HTTPException(status_code=400, detail="A hospital with this name already exists.")
    hospital = Hospital(name=name, city=data.city.strip(), address=data.address, phone=data.phone)
    db.add(hospital)
    db.commit()
    db.refresh(hospital)
    notify("doctor")
    return hospital_out(db, hospital)


@router.patch("/{hospital_id}", response_model=HospitalOut)
def update_hospital(hospital_id: int, data: HospitalUpdate, db: Session = Depends(get_db),
                    _super: User = Depends(require_roles("super_admin"))):
    """Change name, city, address or phone, or open/close a hospital (no bookings are accepted at a closed hospital)."""
    hospital = get_hospital_or_404(db, hospital_id)
    changes = data.model_dump(exclude_unset=True)
    if "name" in changes and changes["name"] is not None:
        name = changes["name"].strip()
        other = db.scalar(select(Hospital).where(func.lower(Hospital.name) == name.lower(), Hospital.id != hospital_id))
        if other:
            raise HTTPException(status_code=400, detail="A hospital with this name already exists.")
        hospital.name = name
    for field in ("city", "address", "phone", "is_active"):
        if field in changes and changes[field] is not None:
            setattr(hospital, field, changes[field])
    db.commit()
    notify("doctor")
    return hospital_out(db, hospital)


@router.post("/{hospital_id}/admins", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_hospital_admin(hospital_id: int, data: HospitalAdminCreate, db: Session = Depends(get_db),
                          _super: User = Depends(require_roles("super_admin"))):
    """Platform admin creates an admin account for this hospital."""
    get_hospital_or_404(db, hospital_id)
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=400, detail="This email is already registered.")
    user = User(name=data.name, email=email, password_hash=hash_password(data.password),
                role="admin", hospital_id=hospital_id)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user_out(db, user)
