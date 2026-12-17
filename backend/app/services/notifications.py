"""Notifications: website (inside the app), email (if SMTP is set) and SMS.

* Website notifications are saved in the database. Patients see their own; staff see their hospital's.
* Email: if SMTP_HOST is set, a real email is sent. Otherwise the message is written to outbox.log.
* SMS: the SMS gateway (such as Twilio) is not connected yet. Every SMS is written to outbox.log,
  so you can see what would have been sent. A gateway can be connected in one function here.
"""
import base64
import logging
import os
import smtplib
import urllib.parse
import urllib.request
from datetime import date
from email.message import EmailMessage
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Appointment, Doctor, Notification, Patient, User, utcnow

log = logging.getLogger("notifications")
ROOT = Path(__file__).resolve().parents[3]
OUTBOX = Path(os.getenv("OUTBOX_PATH", ROOT / "outbox.log"))


def _outbox(channel: str, to: str | None, text: str):
    try:
        with OUTBOX.open("a", encoding="utf-8") as f:
            f.write(f"{utcnow().isoformat(timespec='seconds')} | {channel} | {to or '-'} | {text}\n")
    except OSError:
        log.warning("Could not write the outbox file: %s", OUTBOX)


def send_email(to: str | None, subject: str, body: str):
    """Sends email through the SMTP server. If SMTP_HOST is not set, writes to outbox.log."""
    host = os.getenv("SMTP_HOST")
    if not host or not to:
        _outbox("email", to, f"{subject}: {body}")
        return
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = os.getenv("SMTP_FROM", "smart-hospital@localhost")
    msg["To"] = to
    msg.set_content(body)
    try:
        with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=10) as smtp:
            if os.getenv("SMTP_STARTTLS", "1") == "1":   # 1 for servers such as Gmail; 0 for the local test server
                smtp.starttls()
            if os.getenv("SMTP_USER"):
                smtp.login(os.getenv("SMTP_USER"), os.getenv("SMTP_PASSWORD", ""))
            smtp.send_message(msg)
        _outbox("email-sent", to, subject)
    except Exception:  # an email failure must not stop the hospital work
        log.exception("Email was not sent")
        _outbox("email-failed", to, subject)


def send_sms(phone: str | None, text: str):
    """SMS. If TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN and TWILIO_FROM are set, a real SMS is sent through the Twilio API.
    Otherwise it is only written to outbox.log. Every SMS is also written to the outbox."""
    sid = os.getenv("TWILIO_ACCOUNT_SID")
    token = os.getenv("TWILIO_AUTH_TOKEN")
    sender = os.getenv("TWILIO_FROM")
    if not (sid and token and sender and phone):
        _outbox("sms", phone, text)
        return
    base = os.getenv("TWILIO_BASE_URL", "https://api.twilio.com")
    url = f"{base}/2010-04-01/Accounts/{sid}/Messages.json"
    data = urllib.parse.urlencode({"To": phone, "From": sender, "Body": text}).encode()
    auth = base64.b64encode(f"{sid}:{token}".encode()).decode()
    req = urllib.request.Request(url, data=data, method="POST", headers={
        "Authorization": f"Basic {auth}", "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            _outbox("sms-sent", phone, f"status {resp.status}: {text}")
    except Exception:
        log.exception("SMS was not sent")
        _outbox("sms-failed", phone, text)


def notify_patient(db: Session, patient: Patient, appt: Appointment | None, kind: str, message: str):
    hospital_id = db.get(Doctor, appt.doctor_id).hospital_id if appt else None
    if patient.user_id:
        db.add(Notification(user_id=patient.user_id, hospital_id=hospital_id,
                            appointment_id=appt.id if appt else None, kind=kind, message=message))
        user = db.get(User, patient.user_id)
        if user:
            send_email(user.email, "Smart Hospital", message)
    send_sms(patient.phone, message)


def notify_staff(db: Session, hospital_id: int, kind: str, message: str, appointment_id: int | None = None):
    db.add(Notification(user_id=None, hospital_id=hospital_id, appointment_id=appointment_id, kind=kind, message=message))


def _already(db: Session, appt_id: int, kind: str) -> bool:
    return db.scalar(select(Notification.id).where(Notification.appointment_id == appt_id,
                                                   Notification.kind == kind).limit(1)) is not None


def on_queue_change(db: Session, doctor_id: int):
    """When the queue changes: the next 2 patients get 'turn approaching', and the patient being called gets 'your turn'.
    Each patient gets each kind of message only once."""
    from .queue import _load_state  # lazy import: queue.py is linked to booking

    doctor = db.get(Doctor, doctor_id)
    if doctor is None:
        return
    serving, waiting, _finished, _completed = _load_state(db, doctor, date.today())
    for appt in serving:
        if not _already(db, appt.id, "your_turn"):
            notify_patient(db, db.get(Patient, appt.patient_id), appt, "your_turn",
                           "It is your turn. Please go in to see the doctor.")
    for position, appt in enumerate(waiting[:2], start=1):
        ahead = position - 1 + len(serving)
        if not _already(db, appt.id, "turn_approaching"):
            text = "Your turn is coming up. " + (f"{ahead} patient(s) ahead of you." if ahead else "You are next.")
            notify_patient(db, db.get(Patient, appt.patient_id), appt, "turn_approaching", text)
    db.commit()


def post_doctor_notice(db: Session, doctor: Doctor, kind: str, message: str):
    """Doctor's delay / emergency / info notice: to all patients in the queue and the hospital staff."""
    doctor.notice = message
    doctor.notice_at = utcnow()
    label = {"delay": "doctor_delay", "emergency": "emergency", "info": "doctor_notice"}[kind]
    today = date.today()
    rows = db.scalars(select(Appointment).where(Appointment.doctor_id == doctor.id,
                                                Appointment.appointment_date == today,
                                                Appointment.status.in_(["waiting", "in_consultation"]))).all()
    for appt in rows:
        notify_patient(db, db.get(Patient, appt.patient_id), appt, label, message)
    user = db.get(User, doctor.user_id)
    notify_staff(db, doctor.hospital_id, label, f"{user.name}: {message}")
    db.commit()


def clear_doctor_notice(db: Session, doctor: Doctor):
    doctor.notice = None
    doctor.notice_at = None
    db.commit()


def mark_late(db: Session, appt: Appointment, minutes: int):
    patient = db.get(Patient, appt.patient_id)
    appt.late_eta_minutes = minutes
    doctor = db.get(Doctor, appt.doctor_id)
    notify_staff(db, doctor.hospital_id, "late_arrival",
                 f"Token #{appt.token_no} ({patient.name}) will be about {minutes} minute(s) late.", appt.id)
    db.commit()
