"""Hospital ki hadd: staff sirf apne hospital ka data dekh ya badal sakta hai."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Appointment, Doctor, Hospital, User
from ..schemas import UserOut


def own_hospital_id(user: User) -> int:
    """Staff user ka hospital. Agar account kisi hospital se juda nahi to 403."""
    if user.hospital_id is None:
        raise HTTPException(status_code=403, detail="Your account is not linked to a hospital. Ask the platform admin.")
    return user.hospital_id


def check_same_hospital(user: User, hospital_id: int | None, what: str = "record"):
    if hospital_id is None or hospital_id != own_hospital_id(user):
        raise HTTPException(status_code=403, detail=f"This {what} belongs to another hospital.")


def hospital_name(db: Session, hospital_id: int | None) -> str | None:
    if hospital_id is None:
        return None
    hospital = db.get(Hospital, hospital_id)
    return hospital.name if hospital else None


def doctor_ids_of(db: Session, hospital_id: int) -> list[int]:
    return list(db.scalars(select(Doctor.id).where(Doctor.hospital_id == hospital_id)))


def appointment_hospital_id(db: Session, appt: Appointment) -> int | None:
    doctor = db.get(Doctor, appt.doctor_id)
    return doctor.hospital_id if doctor else None


def check_appointment_in_hospital(db: Session, user: User, appt: Appointment):
    """Reception/admin sirf apne hospital ke doctors ke tokens par kaam kar sakte hain. Doctor ka apna check alag hota hai."""
    if user.role in ("reception", "admin"):
        check_same_hospital(user, appointment_hospital_id(db, appt), "token")


def user_out(db: Session, user: User) -> UserOut:
    return UserOut(id=user.id, name=user.name, email=user.email, role=user.role,
                   hospital_id=user.hospital_id, hospital_name=hospital_name(db, user.hospital_id))
