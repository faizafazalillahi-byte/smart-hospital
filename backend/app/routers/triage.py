import json
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_roles
from ..models import Appointment, Doctor, Patient, TriageAudit, TriageRecord, User
from ..realtime import notify
from ..schemas import OverrideInput, TriageDetail, TriageHistoryItem, TriageInput, TriageResult
from ..services import triage as triage_service
from ..services.scope import check_appointment_in_hospital
from ..services.triage_rules import PRIORITY_LABELS, SYMPTOMS

router = APIRouter(prefix="/triage", tags=["Triage"])

STAFF = ("reception", "doctor", "admin")


def _waiting_appointment(db: Session, appointment_id: int, user: User) -> Appointment:
    appt = db.get(Appointment, appointment_id)
    if appt is None:
        raise HTTPException(status_code=404, detail="Token not found.")
    if user.role == "doctor":
        doctor = db.scalar(select(Doctor).where(Doctor.user_id == user.id))
        if doctor is None or doctor.id != appt.doctor_id:
            raise HTTPException(status_code=403, detail="This is not your patient.")
    check_appointment_in_hospital(db, user, appt)
    if appt.appointment_date != date.today() or appt.status != "waiting":
        raise HTTPException(status_code=400, detail="Triage can only be done for today's waiting patients.")
    return appt


@router.get("/symptoms")
def symptom_list():
    """List of symptoms (key and name). The frontend form is built from this."""
    return [{"key": k, "label": v} for k, v in SYMPTOMS.items()]


@router.post("", response_model=TriageResult)
def run_triage(data: TriageInput, db: Session = Depends(get_db), user: User = Depends(require_roles(*STAFF))):
    """AI + safety rules give the priority from vitals and symptoms, and the patient's place in the queue changes."""
    appt = _waiting_appointment(db, data.appointment_id, user)
    patient = db.get(Patient, appt.patient_id)

    vitals = {
        "heart_rate": data.heart_rate, "bp_systolic": data.bp_systolic, "bp_diastolic": data.bp_diastolic,
        "temperature": data.temperature, "spo2": data.spo2, "pain_level": data.pain_level,
    }
    result = triage_service.assess(patient.age, vitals, data.symptoms)

    db.add(TriageRecord(appointment_id=appt.id, symptoms=",".join(data.symptoms),
                        predicted_priority=result["priority"], **vitals))
    db.add(TriageAudit(appointment_id=appt.id, user_id=user.id, kind="assessment", priority=result["priority"],
                       model_priority=result["model_priority"], rule_priority=result["rule_priority"],
                       reasons=json.dumps(result["reasons"], ensure_ascii=False)))
    appt.priority = result["priority"]
    db.commit()
    notify("queue", appt.doctor_id)
    return TriageResult(appointment_id=appt.id, **result)


@router.post("/{appointment_id}/override")
def override_priority(appointment_id: int, data: OverrideInput, db: Session = Depends(get_db),
                      user: User = Depends(require_roles(*STAFF))):
    """Staff or a doctor can change the AI decision (a reason is required). It is saved in the audit log."""
    appt = _waiting_appointment(db, appointment_id, user)
    last = db.scalar(select(TriageAudit).where(TriageAudit.appointment_id == appt.id)
                     .order_by(TriageAudit.id.desc()).limit(1))
    appt.priority = data.priority
    db.add(TriageAudit(appointment_id=appt.id, user_id=user.id, kind="override", priority=data.priority,
                       model_priority=last.model_priority if last else None,
                       rule_priority=last.rule_priority if last else None,
                       note=data.reason.strip()))
    db.commit()
    notify("queue", appt.doctor_id)
    return {"appointment_id": appt.id, "priority": data.priority, "label": PRIORITY_LABELS[data.priority]}


@router.get("/{appointment_id}", response_model=TriageDetail)
def triage_detail(appointment_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*STAFF))):
    """Triage details and full history of the patient."""
    appt = db.get(Appointment, appointment_id)
    if appt is None:
        raise HTTPException(status_code=404, detail="Token not found.")
    if user.role == "doctor":
        doctor = db.scalar(select(Doctor).where(Doctor.user_id == user.id))
        if doctor is None or doctor.id != appt.doctor_id:
            raise HTTPException(status_code=403, detail="This is not your patient.")

    check_appointment_in_hospital(db, user, appt)
    record = db.scalar(select(TriageRecord).where(TriageRecord.appointment_id == appt.id)
                       .order_by(TriageRecord.id.desc()).limit(1))
    audits = db.scalars(select(TriageAudit).where(TriageAudit.appointment_id == appt.id)
                        .order_by(TriageAudit.id)).all()
    history = []
    for a in audits:
        history.append(TriageHistoryItem(
            kind=a.kind, priority=a.priority, label=PRIORITY_LABELS[a.priority],
            model_label=PRIORITY_LABELS.get(a.model_priority), rule_label=PRIORITY_LABELS.get(a.rule_priority),
            reasons=json.loads(a.reasons) if a.reasons else [], note=a.note,
            by=db.get(User, a.user_id).name, created_at=a.created_at))
    vitals = None
    if record:
        vitals = {k: getattr(record, k) for k in
                  ("heart_rate", "bp_systolic", "bp_diastolic", "temperature", "spo2", "pain_level")}
    return TriageDetail(
        appointment_id=appt.id, priority=appt.priority, label=PRIORITY_LABELS[appt.priority],
        triaged=bool(audits), vitals=vitals,
        symptoms=[s for s in (record.symptoms or "").split(",") if s] if record else [], history=history)
