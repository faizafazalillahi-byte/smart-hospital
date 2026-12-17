from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_roles
from ..models import Appointment, Department, Doctor, DoctorSchedule, Patient, Resource, TriageAudit, User, utcnow
from ..services import triage as triage_service
from ..services.scope import doctor_ids_of, own_hospital_id
from ..services import wait_model
from ..services.triage_rules import PRIORITY_LABELS

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def local_offset() -> timedelta:
    """created_at UTC (naive) me save hota hai, called_at/completed_at server ke local waqt me.
    Dono ko mila kar wait nikalne ke liye UTC se local ka farq (15 minute ke qareeb) chahiye."""
    seconds = (datetime.now() - utcnow()).total_seconds()
    return timedelta(seconds=round(seconds / 900) * 900)


def avg(values):
    return round(sum(values) / len(values), 1) if values else None


@router.get("/overview")
def overview(days: int = Query(default=7, ge=1, le=30), db: Session = Depends(get_db),
             admin: User = Depends(require_roles("admin"))):
    """Admin dashboard ke liye sab kuch: aaj ke numbers, pichle din, busy ghante, doctors ki masroofiyat, triage, resources."""
    now = datetime.now()
    today = now.date()
    start = today - timedelta(days=days - 1)
    offset = local_offset()
    my_doctors = doctor_ids_of(db, own_hospital_id(admin)) or [0]

    appts = db.scalars(select(Appointment).where(Appointment.appointment_date >= start,
                                                 Appointment.appointment_date <= today,
                                                 Appointment.doctor_id.in_(my_doctors))).all()
    todays = [a for a in appts if a.appointment_date == today]
    live = [a for a in todays if a.status != "cancelled"]

    kpis = {
        "total": len(live),
        "waiting": sum(a.status == "waiting" for a in todays),
        "in_consultation": sum(a.status == "in_consultation" for a in todays),
        "completed": sum(a.status == "completed" for a in todays),
        "no_show": sum(a.status == "no_show" for a in todays),
        "cancelled": sum(a.status == "cancelled" for a in todays),
        "walkin": sum(a.source == "walkin" for a in live),
        "online": sum(a.source == "online" for a in live),
    }
    consult_minutes = [(a.completed_at - a.called_at).total_seconds() / 60
                       for a in todays if a.status == "completed" and a.called_at and a.completed_at]
    # Walk-in patient ka intezar: aane (token bane) se bulaye jane tak. Online token ka aane ka waqt maloom nahi hota.
    walkin_waits = [(a.called_at - (a.created_at + offset)).total_seconds() / 60
                    for a in todays if a.source == "walkin" and a.called_at]
    walkin_waits = [w for w in walkin_waits if w >= 0]

    per_day = []
    for i in range(days):
        d = start + timedelta(days=i)
        day_rows = [a for a in appts if a.appointment_date == d and a.status != "cancelled"]
        per_day.append({"date": d.isoformat(), "total": len(day_rows),
                        "completed": sum(a.status == "completed" for a in day_rows),
                        "no_show": sum(a.status == "no_show" for a in day_rows),
                        "walkin": sum(a.source == "walkin" for a in day_rows)})

    hours = Counter(a.called_at.hour for a in appts if a.called_at)
    hourly = [{"hour": h, "count": hours.get(h, 0)} for h in range(24)]

    doctors = []
    for doctor in db.scalars(select(Doctor).where(Doctor.id.in_(my_doctors)).order_by(Doctor.id)).all():
        mine = [a for a in todays if a.doctor_id == doctor.id and a.status != "cancelled"]
        done = [(a.completed_at - a.called_at).total_seconds() / 60
                for a in mine if a.status == "completed" and a.called_at and a.completed_at]
        busy = sum(done) + sum((now - a.called_at).total_seconds() / 60
                               for a in mine if a.status == "in_consultation" and a.called_at)
        schedules = db.scalars(select(DoctorSchedule).where(DoctorSchedule.doctor_id == doctor.id,
                                                            DoctorSchedule.day_of_week == today.weekday())).all()
        elapsed = sum(max(0.0, (min(now, datetime.combine(today, s.end_time))
                                - datetime.combine(today, s.start_time)).total_seconds() / 60) for s in schedules)
        doctors.append({
            "doctor_id": doctor.id, "name": db.get(User, doctor.user_id).name,
            "department": db.get(Department, doctor.department_id).name,
            "is_available": doctor.is_available,
            "completed": sum(a.status == "completed" for a in mine),
            "waiting": sum(a.status in ("waiting", "in_consultation") for a in mine),
            "avg_consult_minutes": avg(done), "configured_avg_minutes": doctor.avg_consult_minutes,
            "utilization_pct": round(min(100.0, 100 * busy / elapsed), 1) if elapsed > 0 else None,
        })

    triaged_ids = set(db.scalars(select(TriageAudit.appointment_id).where(
        TriageAudit.appointment_id.in_([a.id for a in live] or [0]))))
    mix = Counter(PRIORITY_LABELS[a.priority] if a.id in triaged_ids else "Untriaged" for a in live)
    priority_mix = {k: mix.get(k, 0) for k in ["Critical", "High", "Medium", "Low", "Untriaged"]}

    # Staff ne AI ke faisle se kitni dafa ikhtilaf kiya
    audits = db.scalars(select(TriageAudit).where(TriageAudit.appointment_id.in_([a.id for a in appts] or [0]))
                        .order_by(TriageAudit.appointment_id, TriageAudit.id)).all()
    by_appt = defaultdict(list)
    for a in audits:
        by_appt[a.appointment_id].append(a)
    assessments = overrides = upgraded = downgraded = 0
    for rows in by_appt.values():
        for i, a in enumerate(rows):
            if a.kind == "assessment":
                assessments += 1
            else:
                overrides += 1
                if i > 0:
                    upgraded += a.priority < rows[i - 1].priority
                    downgraded += a.priority > rows[i - 1].priority
    oversight = {"assessments": assessments, "overrides": overrides,
                 "override_rate_pct": round(100 * overrides / assessments, 1) if assessments else None,
                 "upgraded": upgraded, "downgraded": downgraded}

    resources = {"beds": Counter(), "rooms": Counter()}
    for r in db.scalars(select(Resource).where(Resource.hospital_id == own_hospital_id(admin))).all():
        resources["beds" if r.type == "bed" else "rooms"][r.status] += 1
    resources = {k: {"total": sum(v.values()), "available": v.get("available", 0),
                     "occupied": v.get("occupied", 0), "maintenance": v.get("maintenance", 0)}
                 for k, v in resources.items()}

    return {
        "generated_at": now.isoformat(timespec="seconds"), "days": days, "kpis": kpis,
        "avg_consult_minutes": avg(consult_minutes), "avg_walkin_wait_minutes": avg(walkin_waits),
        "per_day": per_day, "hourly": hourly, "doctors": doctors, "priority_mix": priority_mix,
        "triage_oversight": oversight, "resources": resources,
        "ai": {"wait_model": wait_model.is_available(), "triage_model": triage_service.is_available()},
    }


@router.get("/export.csv")
def export_csv(days: int = Query(default=7, ge=1, le=90), db: Session = Depends(get_db),
               admin: User = Depends(require_roles("admin"))):
    """Admin ke hospital ke tokens ki CSV (queue aur patient-flow report). Sirf apne hospital ka data."""
    import csv
    import io

    from fastapi.responses import Response

    my = doctor_ids_of(db, own_hospital_id(admin)) or [0]
    start = date.today() - timedelta(days=days - 1)
    rows = db.scalars(select(Appointment).where(Appointment.appointment_date >= start, Appointment.doctor_id.in_(my))
                      .order_by(Appointment.appointment_date, Appointment.doctor_id, Appointment.token_no)).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["date", "token_no", "doctor", "patient", "age", "source", "status", "priority",
                     "created_at", "called_at", "completed_at", "late_eta_minutes"])
    for a in rows:
        doctor = db.get(Doctor, a.doctor_id)
        patient = db.get(Patient, a.patient_id)
        writer.writerow([a.appointment_date.isoformat(), a.token_no, db.get(User, doctor.user_id).name, patient.name,
                         patient.age, a.source, a.status, a.priority, a.created_at, a.called_at or "",
                         a.completed_at or "", a.late_eta_minutes or ""])
    filename = f"tokens_{start.isoformat()}_to_{date.today().isoformat()}.csv"
    return Response(content=buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
