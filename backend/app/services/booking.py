"""Shared token booking logic (online patients and walk-ins both use it)."""
from datetime import date, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from ..models import Appointment, Doctor, DoctorSchedule, Hospital, Patient, User
from ..realtime import notify
from .notifications import notify_patient

MAX_DAYS_AHEAD = 14


def get_day_schedules(db: Session, doctor_id: int, day: date):
    """Is doctor ki us din (weekday) ki schedules."""
    return db.scalars(
        select(DoctorSchedule)
        .where(DoctorSchedule.doctor_id == doctor_id,
               DoctorSchedule.day_of_week == day.weekday())
        .order_by(DoctorSchedule.start_time)
    ).all()


def count_booked(db: Session, doctor_id: int, day: date) -> int:
    """How many tokens have been made, without considering cancellation."""
    return db.scalar(
        select(func.count(Appointment.id)).where(
            Appointment.doctor_id == doctor_id,
            Appointment.appointment_date == day,
            Appointment.status != "cancelled",
        )
    ) or 0


def check_bookable(db: Session, doctor: Doctor, day: date):
    """Returns (can_book, message, schedules, capacity, booked)."""
    schedules = get_day_schedules(db, doctor.id, day)
    capacity = sum(s.max_patients for s in schedules)
    booked = count_booked(db, doctor.id, day)

    today = date.today()
    hospital = db.get(Hospital, doctor.hospital_id) if doctor.hospital_id else None
    if hospital is not None and not hospital.is_active:
        return False, "This hospital is not accepting bookings right now.", schedules, capacity, booked
    if not doctor.is_available:
        return False, "The doctor is not available right now.", schedules, capacity, booked
    if day < today:
        return False, "Bookings cannot be made for a past date.", schedules, capacity, booked
    if day > today + timedelta(days=MAX_DAYS_AHEAD):
        return False, f"Bookings are only open for the next {MAX_DAYS_AHEAD} days.", schedules, capacity, booked
    if not schedules:
        return False, "The doctor is not available on that day.", schedules, capacity, booked
    if day == today and datetime.now().time() >= max(s.end_time for s in schedules):
        return False, "The doctor's hours for today are over.", schedules, capacity, booked
    if booked >= capacity:
        return False, "All tokens for this day are booked.", schedules, capacity, booked
    return True, "Booking is available.", schedules, capacity, booked


def book_token(db: Session, patient: Patient, doctor_id: int, day: date, source: str) -> Appointment:
    # Doctor row lock: if two people book at the same time, token numbers must not clash (PostgreSQL)
    doctor = db.scalar(select(Doctor).where(Doctor.id == doctor_id).with_for_update())
    if doctor is None:
        raise HTTPException(status_code=404, detail="Doctor not found.")

    ok, message, _, _, _ = check_bookable(db, doctor, day)
    if not ok:
        raise HTTPException(status_code=400, detail=message)

    duplicate = db.scalar(
        select(Appointment.id).where(
            Appointment.patient_id == patient.id,
            Appointment.doctor_id == doctor_id,
            Appointment.appointment_date == day,
            Appointment.status != "cancelled",
        )
    )
    if duplicate:
        raise HTTPException(status_code=400, detail="You already have a token with this doctor for this day.")

    # Cancelled tokens are counted too, so a token number is never reused
    last_token = db.scalar(
        select(func.max(Appointment.token_no)).where(
            Appointment.doctor_id == doctor_id,
            Appointment.appointment_date == day,
        )
    ) or 0

    appt = Appointment(patient_id=patient.id, doctor_id=doctor_id, appointment_date=day,
                       token_no=last_token + 1, source=source, status="waiting")
    db.add(appt)
    db.commit()
    db.refresh(appt)
    notify("queue", doctor_id)
    notify_patient(db, patient, appt, "token_booked",
                   f"Token #{appt.token_no} is confirmed for {day:%d %b %Y}. Please arrive on time.")
    db.commit()
    return appt


def appointment_to_out(db: Session, appt: Appointment) -> dict:
    patient = db.get(Patient, appt.patient_id)
    doctor = db.get(Doctor, appt.doctor_id)
    doctor_user = db.get(User, doctor.user_id)
    return {
        "id": appt.id,
        "patient_id": appt.patient_id,
        "patient_name": patient.name,
        "doctor_id": appt.doctor_id,
        "doctor_name": doctor_user.name,
        "appointment_date": appt.appointment_date,
        "token_no": appt.token_no,
        "source": appt.source,
        "status": appt.status,
        "priority": appt.priority,
        "est_wait_minutes": appt.est_wait_minutes,
        "created_at": appt.created_at,
        "hospital_name": db.get(Hospital, doctor.hospital_id).name if doctor.hospital_id else None,
    }
