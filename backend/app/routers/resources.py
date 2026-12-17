from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_roles
from ..models import Appointment, BedAssignment, Doctor, Patient, Resource, User, utcnow
from ..realtime import notify
from ..schemas import BedAssign, ResourceCreate, ResourceOut, ResourceUpdate
from ..services.scope import check_appointment_in_hospital, check_same_hospital, own_hospital_id

router = APIRouter(prefix="/resources", tags=["Resources"])

STAFF = ("admin", "reception", "doctor")

# Rooms aur beds hospital ke hote hain: staff sirf apne hospital ke dekh/badal sakta hai.


def active_assignment(db: Session, resource_id: int):
    return db.scalar(select(BedAssignment).where(BedAssignment.resource_id == resource_id,
                                                 BedAssignment.released_at.is_(None)).limit(1))


def resource_out(db: Session, r: Resource) -> ResourceOut:
    doctor_name, patient = None, None
    if r.type == "room":
        doctor = db.scalar(select(Doctor).where(Doctor.room_id == r.id))
        if doctor:
            doctor_name = db.get(User, doctor.user_id).name
    elif r.status == "occupied":
        a = active_assignment(db, r.id)
        if a:
            appt = db.get(Appointment, a.appointment_id)
            patient = {"appointment_id": appt.id, "token_no": appt.token_no,
                       "patient_name": db.get(Patient, appt.patient_id).name}
    return ResourceOut(id=r.id, name=r.name, type=r.type, status=r.status, doctor_name=doctor_name, patient=patient)


def get_resource_or_404(db: Session, resource_id: int, user: User, lock: bool = False) -> Resource:
    query = select(Resource).where(Resource.id == resource_id)
    resource = db.scalar(query.with_for_update() if lock else query)
    if resource is None:
        raise HTTPException(status_code=404, detail="Resource not found.")
    check_same_hospital(user, resource.hospital_id, resource.type)
    return resource


def check_doctor_owns(db: Session, user: User, appt: Appointment):
    if user.role == "doctor":
        doctor = db.scalar(select(Doctor).where(Doctor.user_id == user.id))
        if doctor is None or doctor.id != appt.doctor_id:
            raise HTTPException(status_code=403, detail="This is not your patient.")


@router.get("", response_model=list[ResourceOut])
def list_resources(db: Session = Depends(get_db), user: User = Depends(require_roles(*STAFF))):
    """Apne hospital ke rooms aur beds (bed par kaun hai, room kis doctor ka hai, sab ke saath)."""
    rows = db.scalars(select(Resource).where(Resource.hospital_id == own_hospital_id(user))
                      .order_by(Resource.type, Resource.id)).all()
    return [resource_out(db, r) for r in rows]


@router.get("/suggest-bed")
def suggest_bed(db: Session = Depends(get_db), user: User = Depends(require_roles(*STAFF))):
    """Pehla khali bed (emergency patient ko foran bed dene ke liye)."""
    bed = db.scalar(select(Resource).where(Resource.type == "bed", Resource.status == "available",
                                           Resource.hospital_id == own_hospital_id(user)).order_by(Resource.id).limit(1))
    if bed is None:
        raise HTTPException(status_code=404, detail="No beds are free.")
    return {"id": bed.id, "name": bed.name}


def name_taken(db: Session, hospital_id: int, kind: str, name: str, except_id: int | None = None) -> bool:
    rows = db.scalars(select(Resource).where(Resource.hospital_id == hospital_id, Resource.type == kind)).all()
    return any(r.name.lower() == name.lower() and r.id != except_id for r in rows)


@router.post("", response_model=ResourceOut, status_code=status.HTTP_201_CREATED)
def create_resource(data: ResourceCreate, db: Session = Depends(get_db), admin: User = Depends(require_roles("admin"))):
    hospital_id = own_hospital_id(admin)
    name = data.name.strip()
    if name_taken(db, hospital_id, data.type, name):
        raise HTTPException(status_code=400, detail=f"A {data.type} with this name already exists.")
    resource = Resource(name=name, type=data.type, status="available", hospital_id=hospital_id)
    db.add(resource)
    db.commit()
    db.refresh(resource)
    notify("resources")
    return resource_out(db, resource)


@router.patch("/{resource_id}", response_model=ResourceOut)
def update_resource(resource_id: int, data: ResourceUpdate, db: Session = Depends(get_db),
                    admin: User = Depends(require_roles("admin"))):
    """Naam badalna, ya maintenance par rakhna / wapas available karna."""
    resource = get_resource_or_404(db, resource_id, admin, lock=True)
    if data.status is not None and resource.type == "bed" and active_assignment(db, resource.id):
        raise HTTPException(status_code=400, detail="A patient is on this bed. Release it first.")
    if data.name is not None:
        name = data.name.strip()
        if name_taken(db, resource.hospital_id, resource.type, name, except_id=resource.id):
            raise HTTPException(status_code=400, detail=f"A {resource.type} with this name already exists.")
        resource.name = name
    if data.status is not None:
        resource.status = data.status
    db.commit()
    notify("resources")
    return resource_out(db, resource)


@router.delete("/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resource(resource_id: int, db: Session = Depends(get_db), admin: User = Depends(require_roles("admin"))):
    resource = get_resource_or_404(db, resource_id, admin, lock=True)
    if resource.type == "room" and db.scalar(select(Doctor).where(Doctor.room_id == resource.id)):
        raise HTTPException(status_code=400, detail="This room is assigned to a doctor. Remove it from the doctor first.")
    if resource.type == "bed" and db.scalar(select(BedAssignment.id).where(BedAssignment.resource_id == resource.id).limit(1)):
        raise HTTPException(status_code=400, detail="This bed has a history. Set it to maintenance instead of deleting it.")
    db.delete(resource)
    db.commit()
    notify("resources")


@router.post("/{resource_id}/assign", response_model=ResourceOut)
def assign_bed(resource_id: int, data: BedAssign, db: Session = Depends(get_db), user: User = Depends(require_roles(*STAFF))):
    """Khali bed kisi aaj ke patient (token) ko dena."""
    bed = get_resource_or_404(db, resource_id, user, lock=True)
    if bed.type != "bed":
        raise HTTPException(status_code=400, detail="This is not a bed.")
    if bed.status != "available":
        raise HTTPException(status_code=400, detail="This bed is not free.")
    appt = db.get(Appointment, data.appointment_id)
    if appt is None:
        raise HTTPException(status_code=404, detail="Token not found.")
    check_appointment_in_hospital(db, user, appt)
    check_doctor_owns(db, user, appt)
    if appt.appointment_date != date.today() or appt.status not in ("waiting", "in_consultation"):
        raise HTTPException(status_code=400, detail="A bed can only be given to today's current patients (waiting or in consultation).")
    already = db.scalar(select(BedAssignment.id).where(BedAssignment.appointment_id == appt.id,
                                                       BedAssignment.released_at.is_(None)).limit(1))
    if already:
        raise HTTPException(status_code=400, detail="This patient already has a bed.")
    db.add(BedAssignment(appointment_id=appt.id, resource_id=bed.id, assigned_by=user.id))
    bed.status = "occupied"
    db.commit()
    notify("resources")
    return resource_out(db, bed)


@router.post("/{resource_id}/release", response_model=ResourceOut)
def release_bed(resource_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*STAFF))):
    """Bed khali karna."""
    bed = get_resource_or_404(db, resource_id, user, lock=True)
    assignment = active_assignment(db, bed.id) if bed.type == "bed" else None
    if assignment is None:
        raise HTTPException(status_code=400, detail="There is no patient on this bed.")
    check_doctor_owns(db, user, db.get(Appointment, assignment.appointment_id))
    assignment.released_at = utcnow()
    bed.status = "available"
    db.commit()
    notify("resources")
    return resource_out(db, bed)
