"""Queue ka logic.

Ordering (sort_key):
  1. Critical (1) sab se pehle, phir High (2): dono me token ki tarteeb (pehle aaya pehle).
  2. Medium (3) aur Low (4): score = priority x AGING_TOKENS + token_no. Is se Low patient bhooka nahi marta:
     Medium patient jo us ke baad AGING_TOKENS se zyada token par aaye wo Low patient se aage nahi ja sakta.
Triage na hui ho to priority 3 (Medium) hoti hai, yaani FCFS.

Waiting time ka andaza:
  * AI model ho to usse (andaza + range),
  * warna purana formula: (jo andar hai + jo pehle waiting hain) x doctor ka average consult time.
"""
from datetime import date, datetime
from math import ceil, floor

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Appointment, Department, Doctor, Patient, TriageAudit
from . import wait_model
from .booking import appointment_to_out

ELDERLY_AGE = 60  # ml/generate_dataset.py ke saath mela hua
AGING_TOKENS = 10  # Medium/Low: Low patient ko ziyada se zyada itne tokens tak peeche rakha ja sakta hai


def sort_key(a: Appointment):
    """Queue me tarteeb. Chhota key = pehle bulaya jaye ga."""
    if a.priority <= 2:
        return (a.priority, a.token_no, a.token_no)
    return (3, a.priority * AGING_TOKENS + a.token_no, a.token_no)


def _load_state(db: Session, doctor: Doctor, day: date):
    appts = db.scalars(
        select(Appointment).where(Appointment.doctor_id == doctor.id,
                                  Appointment.appointment_date == day,
                                  Appointment.status != "cancelled")
    ).all()
    serving = [a for a in appts if a.status == "in_consultation"]
    waiting = sorted((a for a in appts if a.status == "waiting"), key=sort_key)
    finished = sorted((a for a in appts if a.status in ("completed", "no_show")), key=lambda a: a.token_no)
    completed = sorted((a for a in appts if a.status == "completed"),
                       key=lambda a: a.completed_at or datetime.min)
    return serving, waiting, finished, completed


def _estimates(db: Session, doctor: Doctor, serving, waiting, completed, include_new: bool = False):
    """Waiting list ke har patient (aur chahein to ek naye aane wale) ke liye andaza.
    Har item: dict(est, low, high, method). low/high formula me None hote hain."""
    avg = doctor.avg_consult_minutes
    now = datetime.now()
    department = db.get(Department, doctor.department_id).name

    durations = [(a.completed_at - a.called_at).total_seconds() / 60
                 for a in completed if a.called_at and a.completed_at]
    recent_pace = sum(durations[-5:]) / len(durations[-5:]) if durations else float(avg)

    serving_elapsed = 0.0
    if serving and serving[0].called_at:
        serving_elapsed = max(0.0, (now - serving[0].called_at).total_seconds() / 60)

    ages = [db.get(Patient, a.patient_id).age for a in waiting]
    slots = len(waiting) + (1 if include_new else 0)

    rows = []
    for i in range(slots):
        rows.append({
            "patients_ahead": i,
            "serving": 1 if serving else 0,
            "serving_elapsed": serving_elapsed,
            "elderly_ahead": sum(1 for age in ages[:i] if age >= ELDERLY_AGE),
            "doctor_avg_consult": avg,
            "recent_pace": recent_pace,
            "completed_today": len(completed),
            "hour_of_day": now.hour + now.minute / 60,
            "day_of_week": now.weekday(),
            "department": department,
        })

    predictions = wait_model.predict_waits(rows)
    if predictions is None:
        return [dict(est=(avg if serving else 0) + i * avg, low=None, high=None, method="formula")
                for i in range(slots)]

    # Peeche wale patient ka wait aage wale se kam nahi ho sakta
    out, p_max, lo_max, hi_max = [], 0.0, 0.0, 0.0
    for p, lo, hi in predictions:
        p_max, lo_max, hi_max = max(p_max, p), max(lo_max, lo), max(hi_max, hi)
        out.append(dict(est=int(round(p_max)), low=int(floor(lo_max)), high=int(ceil(hi_max)), method="ai"))
    return out


def _entry(db: Session, appt: Appointment, position, est) -> dict:
    data = appointment_to_out(db, appt)
    patient = db.get(Patient, appt.patient_id)
    triaged = db.scalar(select(TriageAudit.id).where(TriageAudit.appointment_id == appt.id).limit(1)) is not None
    data.update(position=position, patient_age=patient.age, patient_gender=patient.gender, triaged=triaged,
                est_wait_minutes=None, est_low=None, est_high=None, est_method=None)
    if est is not None:
        data.update(est_wait_minutes=est["est"], est_low=est["low"], est_high=est["high"], est_method=est["method"])
    return data


def build_queue(db: Session, doctor: Doctor, day: date) -> list[dict]:
    """Doctor ki us din ki poori queue: pehle consultation wala, phir waiting (order me), phir finished."""
    serving, waiting, finished, completed = _load_state(db, doctor, day)
    estimates = _estimates(db, doctor, serving, waiting, completed)

    entries = [_entry(db, a, None, dict(est=0, low=0, high=0, method="none")) for a in serving]
    for i, a in enumerate(waiting):
        entries.append(_entry(db, a, i + 1, estimates[i]))
    entries += [_entry(db, a, None, None) for a in finished]
    for e in entries:
        if e["est_method"] == "none":
            e["est_method"] = None
    return entries


def people_in_queue(db: Session, doctor: Doctor, day: date) -> int:
    """Abhi queue me kitne log hain (andar wala + waiting)."""
    serving, waiting, _finished, _completed = _load_state(db, doctor, day)
    return len(serving) + len(waiting)


def estimate_for_new(db: Session, doctor: Doctor, day: date) -> dict:
    """Agar abhi koi naya patient queue me aaye to uska andaza."""
    serving, waiting, _finished, completed = _load_state(db, doctor, day)
    return _estimates(db, doctor, serving, waiting, completed, include_new=True)[-1]


def next_waiting(db: Session, doctor_id: int, day: date):
    """Agla patient: queue me sab se upar wala (wahi jo position 1 par nazar aata hai)."""
    waiting = db.scalars(
        select(Appointment).where(Appointment.doctor_id == doctor_id,
                                  Appointment.appointment_date == day,
                                  Appointment.status == "waiting")
    ).all()
    return min(waiting, key=sort_key) if waiting else None
