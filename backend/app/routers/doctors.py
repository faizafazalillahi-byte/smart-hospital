from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_roles
from ..models import Doctor, DoctorSchedule, Department, Hospital, Resource, User
from ..schemas import (DoctorCreate, DoctorOut, DoctorUpdate, ScheduleCreate, ScheduleOut,
                       AvailabilityUpdate, SlotInfo)
from ..realtime import notify
from ..services.booking import check_bookable
from ..services.notifications import clear_doctor_notice, post_doctor_notice
from ..services.scope import check_same_hospital, hospital_name, own_hospital_id
from ..schemas import NoticeInput

router = APIRouter(prefix="/doctors", tags=["Doctors"])


def doctor_to_out(db: Session, doctor: Doctor) -> DoctorOut:
    user = db.get(User, doctor.user_id)
    dept = db.get(Department, doctor.department_id)
    room = db.get(Resource, doctor.room_id) if doctor.room_id else None
    schedules = db.scalars(
        select(DoctorSchedule).where(DoctorSchedule.doctor_id == doctor.id)
        .order_by(DoctorSchedule.day_of_week, DoctorSchedule.start_time)
    ).all()
    return DoctorOut(
        id=doctor.id, user_id=doctor.user_id, name=user.name,
        department_id=doctor.department_id, department_name=dept.name,
        room_id=doctor.room_id, avg_consult_minutes=doctor.avg_consult_minutes,
        is_available=doctor.is_available, room_name=room.name if room else None,
        hospital_id=doctor.hospital_id, hospital_name=hospital_name(db, doctor.hospital_id),
        notice=doctor.notice,
        specialization=doctor.specialization,
        schedules=[ScheduleOut.model_validate(s) for s in schedules],
    )


def get_doctor_or_404(db: Session, doctor_id: int) -> Doctor:
    doctor = db.get(Doctor, doctor_id)
    if doctor is None:
        raise HTTPException(status_code=404, detail="Doctor not found.")
    return doctor


def ensure_admin_or_self(doctor: Doctor, user: User):
    """Only the admin or the doctor themselves can change the schedule."""
    if user.role == "admin":
        check_same_hospital(user, doctor.hospital_id, "doctor")
    elif doctor.user_id != user.id:
        raise HTTPException(status_code=403, detail="You can only change your own schedule.")


@router.post("", response_model=DoctorOut, status_code=status.HTTP_201_CREATED)
def create_doctor(data: DoctorCreate, db: Session = Depends(get_db),
                  admin: User = Depends(require_roles("admin"))):
    """Admin creates a doctor profile for a user with the 'doctor' role."""
    user = db.get(User, data.user_id)
    if user is None or user.role != "doctor":
        raise HTTPException(status_code=400, detail="This user does not exist or does not have the 'doctor' role.")
    if db.scalar(select(Doctor).where(Doctor.user_id == data.user_id)):
        raise HTTPException(status_code=400, detail="This user already has a doctor profile.")
    if db.get(Department, data.department_id) is None:
        raise HTTPException(status_code=400, detail="Department not found.")
    hospital_id = own_hospital_id(admin)
    if user.hospital_id not in (None, hospital_id):
        raise HTTPException(status_code=400, detail="This user belongs to another hospital.")
    if data.room_id is not None:
        check_room_free(db, data.room_id, None, hospital_id)
    user.hospital_id = hospital_id

    doctor = Doctor(user_id=data.user_id, department_id=data.department_id, hospital_id=hospital_id,
                    room_id=data.room_id, avg_consult_minutes=data.avg_consult_minutes)
    db.add(doctor)
    db.commit()
    db.refresh(doctor)
    notify("doctor", doctor.id)
    return doctor_to_out(db, doctor)


@router.get("", response_model=list[DoctorOut])
def list_doctors(department_id: int | None = Query(default=None), hospital_id: int | None = Query(default=None),
                 db: Session = Depends(get_db)):
    """List of doctors with their hours (public). Filter with ?hospital_id= and ?department_id=.
    If no hospital is given, only doctors of active hospitals are returned."""
    query = select(Doctor).order_by(Doctor.id)
    if hospital_id is not None:
        query = query.where(Doctor.hospital_id == hospital_id)
    else:
        query = query.where(Doctor.hospital_id.in_(select(Hospital.id).where(Hospital.is_active.is_(True))))
    if department_id is not None:
        query = query.where(Doctor.department_id == department_id)
    return [doctor_to_out(db, d) for d in db.scalars(query).all()]


@router.get("/me/profile", response_model=DoctorOut)
def my_profile(db: Session = Depends(get_db), user: User = Depends(require_roles("doctor"))):
    """The logged-in doctor's own profile."""
    doctor = db.scalar(select(Doctor).where(Doctor.user_id == user.id))
    if doctor is None:
        raise HTTPException(status_code=404, detail="Your doctor profile has not been created yet. Ask the admin.")
    return doctor_to_out(db, doctor)


@router.get("/{doctor_id}", response_model=DoctorOut)
def get_doctor(doctor_id: int, db: Session = Depends(get_db)):
    return doctor_to_out(db, get_doctor_or_404(db, doctor_id))


@router.get("/{doctor_id}/slots", response_model=SlotInfo)
def doctor_slots(doctor_id: int, day: date = Query(alias="date"), db: Session = Depends(get_db)):
    """A doctor's availability on a date: hours, total tokens, booked, remaining."""
    doctor = get_doctor_or_404(db, doctor_id)
    ok, message, schedules, capacity, booked = check_bookable(db, doctor, day)
    return SlotInfo(
        doctor_id=doctor.id, date=day,
        schedules=[ScheduleOut.model_validate(s) for s in schedules],
        total_capacity=capacity, booked=booked,
        remaining=max(capacity - booked, 0), can_book=ok, message=message,
    )


@router.post("/{doctor_id}/schedules", response_model=ScheduleOut, status_code=status.HTTP_201_CREATED)
def add_schedule(doctor_id: int, data: ScheduleCreate, db: Session = Depends(get_db),
                 user: User = Depends(require_roles("admin", "doctor"))):
    doctor = get_doctor_or_404(db, doctor_id)
    ensure_admin_or_self(doctor, user)
    if data.end_time <= data.start_time:
        raise HTTPException(status_code=400, detail="End time must be after start time.")
    schedule = DoctorSchedule(doctor_id=doctor_id, **data.model_dump())
    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    notify("doctor", doctor_id)
    return schedule


@router.delete("/schedules/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_schedule(schedule_id: int, db: Session = Depends(get_db),
                    user: User = Depends(require_roles("admin", "doctor"))):
    schedule = db.get(DoctorSchedule, schedule_id)
    if schedule is None:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    ensure_admin_or_self(get_doctor_or_404(db, schedule.doctor_id), user)
    doctor_id = schedule.doctor_id
    db.delete(schedule)
    db.commit()
    notify("doctor", doctor_id)


def check_room_free(db: Session, room_id: int, doctor_id: int | None = None, hospital_id: int | None = None):
    """The room must exist, be of type 'room', belong to the same hospital, and not be used by another doctor."""
    room = db.get(Resource, room_id)
    if room is None or room.type != "room" or (hospital_id is not None and room.hospital_id != hospital_id):
        raise HTTPException(status_code=400, detail="Room not found.")
    other = db.scalar(select(Doctor).where(Doctor.room_id == room_id, Doctor.id != (doctor_id or 0)))
    if other is not None:
        raise HTTPException(status_code=400, detail="This room is already assigned to another doctor.")


@router.patch("/{doctor_id}", response_model=DoctorOut)
def update_doctor(doctor_id: int, data: DoctorUpdate, db: Session = Depends(get_db),
                  admin: User = Depends(require_roles("admin"))):
    """Admin changes a doctor's department, room or average consultation time (only for their own hospital's doctors)."""
    doctor = get_doctor_or_404(db, doctor_id)
    check_same_hospital(admin, doctor.hospital_id, "doctor")
    changes = data.model_fields_set
    if "department_id" in changes and data.department_id is not None:
        if db.get(Department, data.department_id) is None:
            raise HTTPException(status_code=400, detail="Department not found.")
        doctor.department_id = data.department_id
    if "room_id" in changes:
        if data.room_id is not None:
            check_room_free(db, data.room_id, doctor.id, doctor.hospital_id)
        doctor.room_id = data.room_id
    if "avg_consult_minutes" in changes and data.avg_consult_minutes is not None:
        doctor.avg_consult_minutes = data.avg_consult_minutes
    if "specialization" in changes:
        doctor.specialization = (data.specialization or "").strip() or None
    db.commit()
    notify("doctor", doctor.id)
    return doctor_to_out(db, doctor)


@router.patch("/{doctor_id}/availability", response_model=DoctorOut)
def set_availability(doctor_id: int, data: AvailabilityUpdate, db: Session = Depends(get_db),
                     user: User = Depends(require_roles("admin", "doctor"))):
    """Doctor available / chutti par (on-off)."""
    doctor = get_doctor_or_404(db, doctor_id)
    ensure_admin_or_self(doctor, user)
    doctor.is_available = data.is_available
    db.commit()
    notify("doctor", doctor.id)
    return doctor_to_out(db, doctor)


def _notice_target(db: Session, doctor_id: int, user: User) -> Doctor:
    """A doctor can post only their own notice; reception and admin can post for their hospital's doctors."""
    doctor = get_doctor_or_404(db, doctor_id)
    if user.role == "doctor":
        if doctor.user_id != user.id:
            raise HTTPException(status_code=403, detail="You can only post notices for yourself.")
    else:
        check_same_hospital(user, doctor.hospital_id, "doctor")
    return doctor


@router.post("/{doctor_id}/notice", response_model=DoctorOut)
def post_notice(doctor_id: int, data: NoticeInput, db: Session = Depends(get_db),
                user: User = Depends(require_roles("doctor", "reception", "admin"))):
    """Report a delay or an emergency: patients in the queue get a notification."""
    doctor = _notice_target(db, doctor_id, user)
    post_doctor_notice(db, doctor, data.kind, data.message.strip())
    notify("doctor", doctor.id)
    return doctor_to_out(db, doctor)


@router.delete("/{doctor_id}/notice", response_model=DoctorOut)
def remove_notice(doctor_id: int, db: Session = Depends(get_db),
                  user: User = Depends(require_roles("doctor", "reception", "admin"))):
    doctor = _notice_target(db, doctor_id, user)
    clear_doctor_notice(db, doctor)
    notify("doctor", doctor.id)
    return doctor_to_out(db, doctor)
