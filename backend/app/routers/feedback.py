from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_roles
from ..models import Appointment, Doctor, Feedback, Patient, User
from ..schemas import FeedbackCreate
from ..services.scope import doctor_ids_of, own_hospital_id

router = APIRouter(prefix="/feedback", tags=["Feedback"])


@router.post("", status_code=status.HTTP_201_CREATED)
def give_feedback(data: FeedbackCreate, db: Session = Depends(get_db), user: User = Depends(require_roles("patient"))):
    """Patient apne mukammal (completed) token par sirf ek baar feedback de sakta hai."""
    appt = db.get(Appointment, data.appointment_id)
    if appt is None:
        raise HTTPException(status_code=404, detail="Token not found.")
    patient = db.get(Patient, appt.patient_id)
    if patient.user_id != user.id:
        raise HTTPException(status_code=403, detail="This is not your token.")
    if appt.status != "completed":
        raise HTTPException(status_code=400, detail="You can give feedback after your consultation is complete.")
    if db.scalar(select(Feedback.id).where(Feedback.appointment_id == appt.id)):
        raise HTTPException(status_code=400, detail="You have already given feedback for this visit.")
    fb = Feedback(appointment_id=appt.id, patient_id=patient.id, doctor_id=appt.doctor_id,
                  rating=data.rating, comment=(data.comment or "").strip() or None)
    db.add(fb)
    db.commit()
    return {"id": fb.id, "rating": fb.rating}


@router.get("/doctor/{doctor_id}")
def doctor_rating(doctor_id: int, db: Session = Depends(get_db)):
    """Public: kisi doctor ki average rating aur kitne feedback."""
    count, avg = db.execute(select(func.count(Feedback.id), func.avg(Feedback.rating))
                            .where(Feedback.doctor_id == doctor_id)).one()
    return {"doctor_id": doctor_id, "count": count, "average": round(float(avg), 1) if avg else None}


@router.get("/summary")
def hospital_feedback(db: Session = Depends(get_db), admin: User = Depends(require_roles("admin"))):
    """Hospital admin: apne hospital ke doctors ki rating aur kuch taaza comments."""
    ids = doctor_ids_of(db, own_hospital_id(admin)) or [0]
    total, avg = db.execute(select(func.count(Feedback.id), func.avg(Feedback.rating))
                            .where(Feedback.doctor_id.in_(ids))).one()
    per_doctor = []
    for doc_id in ids:
        if doc_id == 0:
            continue
        c, a = db.execute(select(func.count(Feedback.id), func.avg(Feedback.rating))
                          .where(Feedback.doctor_id == doc_id)).one()
        doctor = db.get(Doctor, doc_id)
        per_doctor.append({"doctor": db.get(User, doctor.user_id).name, "count": c,
                           "average": round(float(a), 1) if a else None})
    comments = db.scalars(select(Feedback).where(Feedback.doctor_id.in_(ids), Feedback.comment.is_not(None))
                          .order_by(Feedback.id.desc()).limit(5)).all()
    return {"count": total, "average": round(float(avg), 1) if avg else None, "per_doctor": per_doctor,
            "recent_comments": [{"rating": f.rating, "comment": f.comment} for f in comments]}
