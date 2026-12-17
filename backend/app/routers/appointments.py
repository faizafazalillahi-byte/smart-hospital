from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_roles
from ..models import Appointment, Doctor, Patient, User
from ..realtime import notify
from ..schemas import AppointmentCreate, AppointmentOut, WalkInCreate
from ..services.booking import book_token, appointment_to_out
from ..services.scope import check_appointment_in_hospital, check_same_hospital, doctor_ids_of, own_hospital_id

router = APIRouter(prefix="/appointments", tags=["Appointments"])


@router.post("", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
def book_online(data: AppointmentCreate, db: Session = Depends(get_db),
                user: User = Depends(require_roles("patient"))):
    """A patient books a doctor's token from home."""
    patient = db.scalar(select(Patient).where(Patient.user_id == user.id))
    if patient is None:
        raise HTTPException(status_code=400, detail="Patient profile not found.")
    appt = book_token(db, patient, data.doctor_id, data.appointment_date, source="online")
    return appointment_to_out(db, appt)


@router.post("/walkin", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
def book_walkin(data: WalkInCreate, db: Session = Depends(get_db),
                _staff: User = Depends(require_roles("reception", "admin"))):
    """Reception creates a token for a walk-in patient for today."""
    doctor = db.get(Doctor, data.doctor_id)
    if doctor is None:
        raise HTTPException(status_code=404, detail="Doctor not found.")
    check_same_hospital(_staff, doctor.hospital_id, "doctor")
    patient = Patient(user_id=None, name=data.name, age=data.age,
                      gender=data.gender, phone=data.phone)
    db.add(patient)
    db.flush()
    try:
        appt = book_token(db, patient, data.doctor_id, date.today(), source="walkin")
    except HTTPException:
        db.rollback()  # booking fail ho to patient bhi save na ho
        raise
    return appointment_to_out(db, appt)


@router.get("/my", response_model=list[AppointmentOut])
def my_appointments(db: Session = Depends(get_db), user: User = Depends(require_roles("patient"))):
    """All tokens of the patient (newest first)."""
    patient = db.scalar(select(Patient).where(Patient.user_id == user.id))
    if patient is None:
        return []
    appts = db.scalars(
        select(Appointment).where(Appointment.patient_id == patient.id)
        .order_by(Appointment.appointment_date.desc(), Appointment.token_no.desc())
    ).all()
    return [appointment_to_out(db, a) for a in appts]


@router.get("", response_model=list[AppointmentOut])
def list_appointments(doctor_id: int | None = Query(default=None),
                      day: date | None = Query(default=None, alias="date"),
                      db: Session = Depends(get_db),
                      user: User = Depends(require_roles("doctor", "reception", "admin"))):
    """Token list for staff (default: today). A doctor sees only their own patients."""
    if user.role == "doctor":
        doctor = db.scalar(select(Doctor).where(Doctor.user_id == user.id))
        if doctor is None:
            raise HTTPException(status_code=404, detail="Your doctor profile has not been created.")
        doctor_id = doctor.id

    if user.role in ("reception", "admin"):
        hospital_id = own_hospital_id(user)
        if doctor_id is not None:
            d = db.get(Doctor, doctor_id)
            if d is None:
                raise HTTPException(status_code=404, detail="Doctor not found.")
            check_same_hospital(user, d.hospital_id, "doctor")
    query = select(Appointment).where(Appointment.appointment_date == (day or date.today()))
    if user.role in ("reception", "admin"):
        query = query.where(Appointment.doctor_id.in_(doctor_ids_of(db, hospital_id) or [0]))
    if doctor_id is not None:
        query = query.where(Appointment.doctor_id == doctor_id)
    appts = db.scalars(query.order_by(Appointment.doctor_id, Appointment.token_no)).all()
    return [appointment_to_out(db, a) for a in appts]


@router.post("/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel_appointment(appointment_id: int, db: Session = Depends(get_db),
                       user: User = Depends(get_current_user)):
    """A patient can cancel their own token; reception and admin can cancel any token."""
    appt = db.get(Appointment, appointment_id)
    if appt is None:
        raise HTTPException(status_code=404, detail="Appointment not found.")

    if user.role in ("reception", "admin"):
        check_appointment_in_hospital(db, user, appt)
    if user.role == "patient":
        patient = db.get(Patient, appt.patient_id)
        if patient.user_id != user.id:
            raise HTTPException(status_code=403, detail="This is not your token.")
    elif user.role not in ("reception", "admin"):
        raise HTTPException(status_code=403, detail="You are not allowed to do this.")

    if appt.status != "waiting":
        raise HTTPException(status_code=400, detail="Only a 'waiting' token can be cancelled.")
    appt.status = "cancelled"
    db.commit()
    db.refresh(appt)
    notify("queue", appt.doctor_id)
    return appointment_to_out(db, appt)
