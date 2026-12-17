from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_roles
from ..models import Patient, User
from ..schemas import PatientOut, PatientUpdate

router = APIRouter(prefix="/patients", tags=["Patients"])


def _my_patient(db: Session, user: User) -> Patient:
    patient = db.scalar(select(Patient).where(Patient.user_id == user.id))
    if patient is None:
        raise HTTPException(status_code=404, detail="Your patient profile was not found.")
    return patient


def _out(patient: Patient, user: User) -> PatientOut:
    return PatientOut(id=patient.id, name=patient.name, age=patient.age, gender=patient.gender,
                      phone=patient.phone, email=user.email)


@router.get("/me", response_model=PatientOut)
def my_profile(db: Session = Depends(get_db), user: User = Depends(require_roles("patient"))):
    return _out(_my_patient(db, user), user)


@router.patch("/me", response_model=PatientOut)
def update_profile(data: PatientUpdate, db: Session = Depends(get_db), user: User = Depends(require_roles("patient"))):
    """Patient apna naam, umar, gender aur phone badal sakta hai. Email aur password yahan nahi badalte."""
    patient = _my_patient(db, user)
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        if value is not None:
            setattr(patient, field, value)
    if changes.get("name"):
        user.name = changes["name"]
    db.commit()
    return _out(patient, user)
