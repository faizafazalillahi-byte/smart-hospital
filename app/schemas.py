from datetime import date, time, datetime
from typing import Literal, Optional
from pydantic import BaseModel, EmailStr, Field, model_validator

from .services.triage_rules import SYMPTOMS as _SYMPTOMS


class PatientRegister(BaseModel):
    """Patient khud register karta hai (role hamesha 'patient' hota hai)."""
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=6, max_length=64)
    age: int = Field(ge=0, le=120)
    gender: Literal["male", "female", "other"]
    phone: str = Field(min_length=7, max_length=20)


class StaffCreate(BaseModel):
    """Sirf admin staff account banata hai."""
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=6, max_length=64)
    role: Literal["doctor", "reception", "admin"]


class UserOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: str

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    name: str


# ---------------- Stage 3: Departments, Doctors, Schedules, Appointments ----------------
class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)


class DepartmentOut(BaseModel):
    id: int
    name: str

    model_config = {"from_attributes": True}


class ScheduleCreate(BaseModel):
    day_of_week: int = Field(ge=0, le=6, description="0=Monday ... 6=Sunday")
    start_time: time
    end_time: time
    max_patients: int = Field(default=30, ge=1, le=200)


class ScheduleOut(BaseModel):
    id: int
    day_of_week: int
    start_time: time
    end_time: time
    max_patients: int

    model_config = {"from_attributes": True}


class DoctorCreate(BaseModel):
    user_id: int
    department_id: int
    room_id: Optional[int] = None
    avg_consult_minutes: int = Field(default=10, ge=1, le=120)


class AvailabilityUpdate(BaseModel):
    is_available: bool


class DoctorOut(BaseModel):
    id: int
    user_id: int
    name: str
    department_id: int
    department_name: str
    room_id: Optional[int]
    avg_consult_minutes: int
    is_available: bool
    schedules: list[ScheduleOut]


class SlotInfo(BaseModel):
    doctor_id: int
    date: date
    schedules: list[ScheduleOut]
    total_capacity: int
    booked: int
    remaining: int
    can_book: bool
    message: str


class AppointmentCreate(BaseModel):
    doctor_id: int
    appointment_date: date


class WalkInCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    age: int = Field(ge=0, le=120)
    gender: Literal["male", "female", "other"]
    phone: str = Field(min_length=7, max_length=20)
    doctor_id: int


class AppointmentOut(BaseModel):
    id: int
    patient_id: int
    patient_name: str
    doctor_id: int
    doctor_name: str
    appointment_date: date
    token_no: int
    source: str
    status: str
    priority: int
    est_wait_minutes: Optional[int]
    created_at: datetime


# ---------------- Stage 4: Queue ----------------
class QueueEntryOut(AppointmentOut):
    position: Optional[int] = None        # waiting patients ke liye: 1 = agla number
    triaged: Optional[bool] = None        # triage ho chuki hai?
    est_low: Optional[int] = None         # AI range: kam se kam (minute)
    est_high: Optional[int] = None        # AI range: zyada se zyada (minute)
    est_method: Optional[str] = None      # "ai" ya "formula"
    patient_age: Optional[int] = None
    patient_gender: Optional[str] = None


class DoctorQueueSummary(BaseModel):
    doctor_id: int
    doctor_name: str
    now_serving_token: Optional[int]
    waiting_count: int
    completed_today: int
    est_wait_for_new_minutes: int
    est_low: Optional[int] = None
    est_high: Optional[int] = None
    est_method: Optional[str] = None


class MyQueueStatus(BaseModel):
    appointment_id: int
    doctor_id: int
    doctor_name: str
    token_no: int
    status: str
    position: Optional[int]
    patients_ahead: int
    est_wait_minutes: Optional[int]
    est_low: Optional[int] = None
    est_high: Optional[int] = None
    est_method: Optional[str] = None
    now_serving_token: Optional[int]


# ---------------- Stage 9: Triage ----------------

SymptomKey = Literal[tuple(_SYMPTOMS.keys())]  # type: ignore[valid-type]


class TriageInput(BaseModel):
    appointment_id: int
    heart_rate: int = Field(ge=20, le=250)
    bp_systolic: int = Field(ge=40, le=300)
    bp_diastolic: int = Field(ge=20, le=200)
    temperature: float = Field(ge=30, le=45)
    spo2: int = Field(ge=50, le=100)
    pain_level: int = Field(ge=0, le=10)
    symptoms: list[SymptomKey] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_bp(self):
        if self.bp_diastolic >= self.bp_systolic:
            raise ValueError("Neeche wala BP upar wale BP se kam hona chahiye")
        self.symptoms = list(dict.fromkeys(self.symptoms))   # duplicate hatao
        return self


class TriageResult(BaseModel):
    appointment_id: int
    priority: int
    label: str
    model_priority: Optional[int]
    model_label: Optional[str]
    rule_priority: Optional[int]
    rule_label: Optional[str]
    reasons: list[str]
    findings: list[str]
    probabilities: Optional[dict[str, float]]
    method: str


class OverrideInput(BaseModel):
    priority: int = Field(ge=1, le=4)
    reason: str = Field(min_length=3, max_length=300)


class TriageHistoryItem(BaseModel):
    kind: str
    priority: int
    label: str
    model_label: Optional[str]
    rule_label: Optional[str]
    reasons: list[str]
    note: Optional[str]
    by: str
    created_at: datetime


class TriageDetail(BaseModel):
    appointment_id: int
    priority: int
    label: str
    triaged: bool
    vitals: Optional[dict]
    symptoms: list[str]
    history: list[TriageHistoryItem]
