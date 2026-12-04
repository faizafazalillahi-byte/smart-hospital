from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_roles
from ..models import Appointment, Doctor, Patient, User
from ..realtime import notify
from ..schemas import QueueEntryOut, DoctorQueueSummary, MyQueueStatus
from ..services.queue import build_queue, estimate_for_new, next_waiting

router = APIRouter(prefix="/queue", tags=["Queue"])


def my_doctor(db: Session, user: User) -> Doctor:
    doctor = db.scalar(select(Doctor).where(Doctor.user_id == user.id))
    if doctor is None:
        raise HTTPException(status_code=404, detail="Aap ka doctor profile abhi nahi bana. Admin se kahein.")
    return doctor


def entry_for(db: Session, doctor: Doctor, appointment_id: int) -> dict:
    return next(e for e in build_queue(db, doctor, date.today()) if e["id"] == appointment_id)


@router.get("/doctor/{doctor_id}", response_model=DoctorQueueSummary)
def doctor_queue_summary(doctor_id: int, db: Session = Depends(get_db)):
    """Public: kis ka token chal raha hai, kitne waiting hain, naye patient ko kitna wait (bina patient ke naam)."""
    doctor = db.get(Doctor, doctor_id)
    if doctor is None:
        raise HTTPException(status_code=404, detail="Doctor nahi mila.")
    entries = build_queue(db, doctor, date.today())
    serving = [e for e in entries if e["status"] == "in_consultation"]
    waiting = [e for e in entries if e["status"] == "waiting"]
    completed = [e for e in entries if e["status"] == "completed"]
    est = estimate_for_new(db, doctor, date.today())
    return DoctorQueueSummary(
        doctor_id=doctor.id,
        doctor_name=db.get(User, doctor.user_id).name,
        now_serving_token=serving[0]["token_no"] if serving else None,
        waiting_count=len(waiting),
        completed_today=len(completed),
        est_wait_for_new_minutes=est["est"],
        est_low=est["low"],
        est_high=est["high"],
        est_method=est["method"],
    )


@router.get("/doctor/{doctor_id}/entries", response_model=list[QueueEntryOut])
def doctor_queue_entries(doctor_id: int, db: Session = Depends(get_db),
                         _staff: User = Depends(require_roles("reception", "admin"))):
    """Reception/Admin: kisi bhi doctor ki aaj ki poori queue (naam ke saath)."""
    doctor = db.get(Doctor, doctor_id)
    if doctor is None:
        raise HTTPException(status_code=404, detail="Doctor nahi mila.")
    return build_queue(db, doctor, date.today())


@router.get("/my-status", response_model=list[MyQueueStatus])
def my_queue_status(db: Session = Depends(get_db), user: User = Depends(require_roles("patient"))):
    """Patient apne aaj ke token ki position aur estimated wait dekhta hai."""
    patient = db.scalar(select(Patient).where(Patient.user_id == user.id))
    if patient is None:
        return []
    today = date.today()
    mine = db.scalars(
        select(Appointment).where(Appointment.patient_id == patient.id,
                                  Appointment.appointment_date == today,
                                  Appointment.status != "cancelled")
    ).all()

    result = []
    for appt in mine:
        doctor = db.get(Doctor, appt.doctor_id)
        entries = build_queue(db, doctor, today)
        serving = [e for e in entries if e["status"] == "in_consultation"]
        me = next(e for e in entries if e["id"] == appt.id)
        position = me["position"]
        ahead = 0
        if position is not None:
            ahead = (position - 1) + (1 if serving else 0)
        result.append(MyQueueStatus(
            appointment_id=appt.id, doctor_id=doctor.id,
            doctor_name=me["doctor_name"], token_no=appt.token_no, status=appt.status,
            position=position, patients_ahead=ahead, est_wait_minutes=me["est_wait_minutes"],
            est_low=me["est_low"], est_high=me["est_high"], est_method=me["est_method"],
            now_serving_token=serving[0]["token_no"] if serving else None,
        ))
    return result


@router.get("/today", response_model=list[QueueEntryOut])
def my_queue_today(db: Session = Depends(get_db), user: User = Depends(require_roles("doctor"))):
    """Doctor ki aaj ki poori queue (order me)."""
    return build_queue(db, my_doctor(db, user), date.today())


@router.post("/call-next", response_model=QueueEntryOut)
def call_next(db: Session = Depends(get_db), user: User = Depends(require_roles("doctor"))):
    """Doctor 'Next patient' dabata hai: agla patient consultation me chala jata hai."""
    doctor = db.scalar(select(Doctor).where(Doctor.user_id == user.id).with_for_update())
    if doctor is None:
        raise HTTPException(status_code=404, detail="Aap ka doctor profile abhi nahi bana. Admin se kahein.")
    today = date.today()

    busy = db.scalar(select(Appointment.id).where(
        Appointment.doctor_id == doctor.id, Appointment.appointment_date == today,
        Appointment.status == "in_consultation"))
    if busy:
        raise HTTPException(status_code=400, detail="Pehle maujooda patient ki consultation complete karein.")

    appt = next_waiting(db, doctor.id, today)
    if appt is None:
        raise HTTPException(status_code=404, detail="Queue me koi patient intezar me nahi hai.")

    appt.status = "in_consultation"
    appt.called_at = datetime.now()
    db.commit()
    notify("queue", doctor.id)
    return entry_for(db, doctor, appt.id)


@router.post("/{appointment_id}/complete", response_model=QueueEntryOut)
def complete_consultation(appointment_id: int, db: Session = Depends(get_db),
                          user: User = Depends(require_roles("doctor"))):
    """Doctor consultation khatam karta hai."""
    doctor = my_doctor(db, user)
    appt = db.get(Appointment, appointment_id)
    if appt is None or appt.doctor_id != doctor.id:
        raise HTTPException(status_code=404, detail="Aap ke paas ye token nahi mila.")
    if appt.status != "in_consultation":
        raise HTTPException(status_code=400, detail="Ye patient abhi consultation me nahi hai.")
    appt.status = "completed"
    appt.completed_at = datetime.now()
    db.commit()
    notify("queue", doctor.id)
    return entry_for(db, doctor, appt.id)


@router.post("/{appointment_id}/no-show", response_model=QueueEntryOut)
def mark_no_show(appointment_id: int, db: Session = Depends(get_db),
                 user: User = Depends(require_roles("doctor", "reception", "admin"))):
    """Patient bulane par nahi aaya: 'no_show' mark karein, queue aage chalti hai."""
    appt = db.get(Appointment, appointment_id)
    if appt is None:
        raise HTTPException(status_code=404, detail="Token nahi mila.")
    doctor = db.get(Doctor, appt.doctor_id)
    if user.role == "doctor" and doctor.user_id != user.id:
        raise HTTPException(status_code=403, detail="Ye aap ka patient nahi hai.")
    if appt.status != "waiting":
        raise HTTPException(status_code=400, detail="Sirf 'waiting' token no-show ho sakta hai.")
    appt.status = "no_show"
    db.commit()
    notify("queue", doctor.id)
    return entry_for(db, doctor, appt.id)
