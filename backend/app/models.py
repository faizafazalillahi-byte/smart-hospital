from datetime import datetime, date, time, timezone
from sqlalchemy import String, Integer, Float, Boolean, Date, Time, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base


def utcnow() -> datetime:
    """Abhi ka UTC waqt (naive). datetime.utcnow() Python ke naye versions me hata diya jaye ga."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Hospital(Base):
    """Ek hospital. Doctors, rooms/beds aur staff kisi ek hospital ke hote hain (patients nahi)."""
    __tablename__ = "hospitals"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True)
    city: Mapped[str] = mapped_column(String(80), default="Daska")
    address: Mapped[str | None] = mapped_column(String(250), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))  # patient / doctor / reception / admin / super_admin
    hospital_id: Mapped[int | None] = mapped_column(ForeignKey("hospitals.id"), nullable=True, index=True)  # staff ka hospital (patient aur super_admin ka khali)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Department(Base):
    __tablename__ = "departments"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)


class Resource(Base):
    __tablename__ = "resources"  # rooms aur beds
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))          # e.g. "OPD Room 3", "Bed 12"
    type: Mapped[str] = mapped_column(String(20))           # room / bed
    status: Mapped[str] = mapped_column(String(20), default="available")  # available / occupied / maintenance
    hospital_id: Mapped[int | None] = mapped_column(ForeignKey("hospitals.id"), nullable=True, index=True)


class Doctor(Base):
    __tablename__ = "doctors"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    room_id: Mapped[int | None] = mapped_column(ForeignKey("resources.id"), nullable=True)
    notice: Mapped[str | None] = mapped_column(String(200), nullable=True)      # doctor ka delay / emergency notice
    notice_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    specialization: Mapped[str | None] = mapped_column(String(120), nullable=True)   # e.g. 'Heart specialist'
    hospital_id: Mapped[int | None] = mapped_column(ForeignKey("hospitals.id"), nullable=True, index=True)
    avg_consult_minutes: Mapped[int] = mapped_column(Integer, default=10)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)


class DoctorSchedule(Base):
    __tablename__ = "doctor_schedules"
    id: Mapped[int] = mapped_column(primary_key=True)
    doctor_id: Mapped[int] = mapped_column(ForeignKey("doctors.id"))
    day_of_week: Mapped[int] = mapped_column(Integer)       # 0=Monday ... 6=Sunday
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    max_patients: Mapped[int] = mapped_column(Integer, default=30)


class Patient(Base):
    __tablename__ = "patients"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)  # walk-in ka account nahi hota
    name: Mapped[str] = mapped_column(String(100))
    age: Mapped[int] = mapped_column(Integer)
    gender: Mapped[str] = mapped_column(String(10))
    phone: Mapped[str] = mapped_column(String(20))


class Appointment(Base):
    __tablename__ = "appointments"   # appointment + token + queue entry, sab yahin
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"))
    doctor_id: Mapped[int] = mapped_column(ForeignKey("doctors.id"))
    appointment_date: Mapped[date] = mapped_column(Date)
    token_no: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(20), default="online")   # online / walkin
    status: Mapped[str] = mapped_column(String(20), default="waiting")  # waiting / in_consultation / completed / cancelled / no_show
    priority: Mapped[int] = mapped_column(Integer, default=3)           # 1=Critical, 2=High, 3=Medium, 4=Low
    est_wait_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    late_eta_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)   # patient ne bataya ke itni der se aayega
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    called_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class BedAssignment(Base):
    """Kis bed par kaun sa patient (token) hai. released_at khali = abhi bed par hai."""
    __tablename__ = "bed_assignments"
    id: Mapped[int] = mapped_column(primary_key=True)
    appointment_id: Mapped[int] = mapped_column(ForeignKey("appointments.id"), index=True)
    resource_id: Mapped[int] = mapped_column(ForeignKey("resources.id"), index=True)
    assigned_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    assigned_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    released_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class TriageAudit(Base):
    """Triage ka hisaab kitaab: kis ne, kab, kya priority di (AI se ya hath se badli). Audit trail."""
    __tablename__ = "triage_audit"
    id: Mapped[int] = mapped_column(primary_key=True)
    appointment_id: Mapped[int] = mapped_column(ForeignKey("appointments.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(20))               # assessment / override
    priority: Mapped[int] = mapped_column(Integer)              # final priority
    model_priority: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rule_priority: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reasons: Mapped[str | None] = mapped_column(Text, nullable=True)   # JSON list
    note: Mapped[str | None] = mapped_column(Text, nullable=True)      # override ki wajah
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class TriageRecord(Base):
    __tablename__ = "triage_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    appointment_id: Mapped[int] = mapped_column(ForeignKey("appointments.id"))
    heart_rate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bp_systolic: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bp_diastolic: Mapped[int | None] = mapped_column(Integer, nullable=True)
    temperature: Mapped[float | None] = mapped_column(Float, nullable=True)
    spo2: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pain_level: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 0-10
    symptoms: Mapped[str | None] = mapped_column(Text, nullable=True)
    predicted_priority: Mapped[int | None] = mapped_column(Integer, nullable=True)  # AI output (Stage 9)


class Notification(Base):
    """Website notification. user_id khali = hospital staff ke liye (broadcast), warna sirf us patient ke liye."""
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    hospital_id: Mapped[int | None] = mapped_column(ForeignKey("hospitals.id"), nullable=True, index=True)
    appointment_id: Mapped[int | None] = mapped_column(ForeignKey("appointments.id"), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(30))
    message: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class NotificationRead(Base):
    """Kaun se user ne kaun si notification padh li (staff broadcasts ke liye bhi)."""
    __tablename__ = "notification_reads"
    id: Mapped[int] = mapped_column(primary_key=True)
    notification_id: Mapped[int] = mapped_column(ForeignKey("notifications.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    read_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Feedback(Base):
    """Patient ka feedback: ek completed token par sirf ek baar."""
    __tablename__ = "feedback"
    id: Mapped[int] = mapped_column(primary_key=True)
    appointment_id: Mapped[int] = mapped_column(ForeignKey("appointments.id"), unique=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"))
    doctor_id: Mapped[int] = mapped_column(ForeignKey("doctors.id"), index=True)
    rating: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
