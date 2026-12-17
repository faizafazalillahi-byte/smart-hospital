# AI-Based Smart Hospital Queue & Resource Management System

**Project documentation.** This document describes what the system does, how it is built, and what it does not do yet.

> **Note on authorship:** This document was drafted with the help of an AI assistant (Claude). Every fact in it was checked against the source code, the automated tests, and the generated reports in this project. Team members should read, correct, and understand it before using it in a report or presentation.

---

## 1. Purpose

Patients in an outpatient (OPD) clinic often wait a long time without knowing when the doctor is available. Hospital staff manage queues on paper or by hand.

This system lets a patient:
- choose a hospital, department, and doctor,
- see the doctor's hours and availability,
- book a digital token for a day up to 14 days ahead,
- follow their queue position and an estimated waiting time from their phone or computer.

It also gives hospital staff tools to manage queues, assign urgency (triage), manage rooms and beds, and see reports. The platform supports more than one hospital.

**Scope:** outpatient queues, selected rooms and beds, and multiple hospitals on one platform. Billing, electronic medical records, and payments are out of scope.

**Pilot:** the default demo data uses two placeholder hospitals in Daska. `backend/data/daska_hospitals.json` lists seven hospitals in Daska found in online sources (not a complete list; details conflict between sources and must be confirmed). `import_hospitals.py` adds them as demo hospitals with demo staff and demo doctors. The system has not been used in a real hospital.

---

## 2. Users and roles

| Role | Who | Main actions |
|---|---|---|
| `patient` | Patient with an account | Register, book tokens, follow live queue, report late arrival, give feedback, edit profile |
| `reception` | Hospital reception staff | Issue walk-in tokens, run triage, assign beds, cancel tokens, see doctor suggestion |
| `doctor` | Doctor | Call next patient, complete or mark no-show, run triage, change availability, post delay notice, set own hours |
| `admin` | Hospital administrator | Dashboard, doctors, rooms and beds, staff accounts, tokens and patients, CSV report |
| `super_admin` | Platform administrator | Create and open or close hospitals, create hospital admins, see all hospitals |

A staff user belongs to one hospital and can only see and change that hospital's data. A patient can book at any open hospital.

---

## 3. Features

### 3.1 Patient
- **Register and log in.** Passwords are stored as bcrypt hashes. Login returns a JWT token with an expiry.
- **Find a doctor.** Filter by hospital, department, or doctor name. Each card shows hours, room, and average minutes per patient.
- **Book a token.** The system checks that the doctor is available, the hospital is open, the day has a schedule, the date is within 14 days, and the day's capacity is not full. A patient can hold only one token per doctor per day.
- **Live queue.** Shows token number, position, patients ahead, estimated wait (with a range), and the current token being served. Updates over WebSocket, with a polling backup.
- **Notifications.** A bell in the navigation bar shows unread notifications.
- **Turn approaching.** Position 2 shows "your turn is approaching"; position 1 shows "you are next".
- **Running late.** A patient can tell the clinic they will be 5 to 60 minutes late.
- **Feedback.** After a completed consultation, the patient can rate the visit from 1 to 5 with an optional comment. One feedback per visit.
- **Profile.** Name, age, gender, and phone can be changed. Email cannot.

### 3.2 Reception
- **Walk-in token.** Creates a token for today and a patient record (no login).
- **Doctor suggestion.** Lists the doctors of this hospital ordered by estimated wait for a new patient. The reception can choose the top one with one click.
- **Triage.** Enter vitals and symptoms. The system returns a priority (Critical, High, Medium, Low), the reasons, and the AI probabilities. Staff can change the priority with a written reason, and the change is recorded.
- **Beds.** Assign a free bed to a patient who is waiting or in consultation. Release a bed when the patient leaves.

### 3.3 Doctor
- **Queue panel.** Shows the patient being seen, the waiting list, and finished visits.
- **Call next patient.** Calls the first patient in queue order. Only one patient can be in consultation at a time.
- **Complete consultation** and **no-show**.
- **Triage** and priority change, the same as reception.
- **Notice to patients.** Post a delay, emergency, or information notice. All waiting patients and the hospital staff get a notification, and the notice appears on the patients' live pages. Notices can be cleared.
- **Availability.** Mark self as on leave; booking closes for new patients.
- **Specialization.** Admin can set or clear a doctor's specialization in the Doctors tab.

### 3.4 Hospital admin
- **Dashboard.** Today's counts (total, waiting, in consultation, completed, no-show, cancelled), online and walk-in split, average consultation time, average walk-in wait, tokens per day chart (7, 14, or 30 days), busiest hours, doctor utilization, priority mix, AI oversight (how often staff changed the AI's priority), bed and room counts, patient feedback summary.
- **Doctors.** Create a doctor account with department, room, average consultation time, and optional specialization. Edit a doctor's room, average time, and specialization. Set weekly hours (one day or every day). Hours are required before patients can book.
- **Rooms and beds.** Create, rename, set to maintenance, delete (only if unused). Each room belongs to at most one doctor.
- **Tokens and patients.** List tokens for any date, cancel a waiting token. List the hospital's patients with their visit counts.
- **Users.** Create reception and admin accounts for the same hospital.
- **Report.** Download a CSV of tokens for the last 1 to 90 days.

### 3.5 Platform admin
- Overview of all hospitals: doctors, staff, beds, tokens today, completed, waiting now, and admins.
- Create a hospital, add its admin, and open or close it. A closed hospital disappears from the patient list and cannot take bookings.

---

## 4. Architecture

```
Browser (React + Vite + Tailwind)
   |  REST (JSON, JWT)            WebSocket (ids only, then REST refetch)
   v                                         |
FastAPI application ---------------------------+
   |- routers        (HTTP endpoints, role checks)
   |- services       (booking rules, queue order, triage, wait model,
   |                  notifications, hospital scope)
   |- models         (SQLAlchemy ORM, 14 tables)
   |- migrate.py     (adds new columns to an existing database)
   v
PostgreSQL

AI models (joblib files in ml/trained_models) are loaded by the services.
If a model file is missing, the system uses the old formula or safety rules.
```

Key points:
- The **WebSocket** sends only an event name and a doctor id. The browser then asks the REST API for its own data, so private data never travels over the socket.
- The **database schema** is created by SQLAlchemy at start-up. New columns on old tables are added by `app/migrate.py`, so existing data is kept.
- The **frontend** keeps the JWT in the browser and sends it with every request.

---

## 5. Technology

| Part | Technology | Version used in testing |
|---|---|---|
| Frontend | React, Vite, Tailwind CSS, React Router | React 19.3, Vite 8.3, Tailwind 4.3, Router 7.18 |
| Backend | Python, FastAPI, Uvicorn, SQLAlchemy, Pydantic | FastAPI 0.163, SQLAlchemy 2.1, Pydantic 2.14 |
| Database | PostgreSQL | 16 (tests) and 17 (pilot laptop) |
| Security | PyJWT, bcrypt | PyJWT 2.x, bcrypt 5.x |
| AI / analysis | pandas, NumPy, scikit-learn, joblib, matplotlib | scikit-learn 1.9 |
| Live updates | WebSocket (FastAPI) | websockets 17.x |
| Tests | pytest | pytest 9.x |

Languages: Python (backend, ML), JavaScript/JSX (frontend), SQL (database), Windows batch (setup scripts).

---

## 6. Data model (14 tables)

| Table | Purpose |
|---|---|
| `hospitals` | One row per hospital (name, city, open or closed) |
| `users` | Login accounts for all roles; staff have a `hospital_id` |
| `patients` | Patient details. Walk-in patients have no user account |
| `departments` | Shared list of departments |
| `resources` | Rooms and beds (type, status, hospital) |
| `doctors` | Doctor profile: user, department, room, hospital, average minutes, availability, notice, specialization |
| `doctor_schedules` | Weekly hours per doctor (day, start, end, max patients) |
| `appointments` | One token: doctor, date, token number, source, status, priority, times, late estimate |
| `triage_records` | Vitals and symptoms of a triage run |
| `triage_audit` | Every triage and every staff override, with who, when, and why |
| `bed_assignments` | Which patient had which bed, and when it was released |
| `notifications` | Website notifications (for one patient, or as a broadcast to a hospital's staff) |
| `notification_reads` | Which user has read which notification |
| `feedback` | Patient rating and comment for one completed visit |

Appointment statuses: `waiting`, `in_consultation`, `completed`, `no_show`, `cancelled`.

---

## 7. Business rules

**Booking** (`app/services/booking.py`):
1. The hospital is open.
2. The doctor is available.
3. The doctor has hours on that weekday.
4. The date is not in the past and is at most 14 days ahead.
5. Today's hours have not ended.
6. The day is not full (sum of `max_patients` in the day's schedules).
7. The patient has no other token with this doctor on this day.

Token numbers increase per doctor per day. Cancelled tokens keep their number, so numbers are not reused. The doctor row is locked during booking (`SELECT ... FOR UPDATE`) so two bookings cannot take the same number.

**Queue order** (`app/services/queue.py`):
- Critical (1) and High (2): by token number.
- Medium (3) and Low (4): by `priority × 10 + token number`. This is "aging": a Low patient is not pushed back forever.
- Patients without triage are treated as Medium.
- The patient who is called next is always the first item in this order. The position shown to the patient uses the same order.

**Estimated wait:** the AI wait model if it is loaded, otherwise `(patients ahead) × doctor's average minutes`.

**Beds:** only today's waiting or in-consultation patient can get a bed. A patient can have one bed at a time. A bed with a patient cannot go to maintenance.

**Hospital scope:** every staff endpoint checks that the record belongs to the user's hospital. A failed check returns HTTP 403.

---

## 8. AI components

### 8.1 Wait-time model
- **Input:** patients ahead, whether someone is being served and for how long, elderly patients ahead, doctor's average, recent pace, patients completed today, hour, weekday, department.
- **Output:** median estimate and a 10%–90% range.
- **Model:** Gradient Boosting, chosen on validation data among Linear Regression, Random Forest, and Gradient Boosting.
- **Data:** synthetic. A queue simulator produces about 40,000 patients over 240 working days.
- **Result on test data:** mean absolute error 5.83 minutes, against 6.55 for the old formula (about 11% better). The 80% range contained the actual wait 79.9% of the time.
- **Limitation:** the data is simulated, so real accuracy is unknown. The model is weaker for very long queues (11+ patients ahead), where there is little training data.

### 8.2 Triage model and safety rules
- **Input:** age, heart rate, blood pressure (upper and lower), temperature, oxygen saturation, pain (0–10), and nine symptom flags.
- **Output:** priority 1 (Critical) to 4 (Low), with probabilities.
- **Decision:** the model's probabilities are combined with a cost matrix. Under-triage (calling a patient less urgent than they are) costs more than over-triage. The chosen priority has the lowest expected cost.
- **Safety rules** (`app/services/triage_rules.py`): fixed rules, for example oxygen below 85% gives Critical. The final priority is the more urgent of the model and the rules. The rules are a simplified student design, not a clinical guideline.
- **Result on test data (synthetic):** accuracy 63.8%, Critical recall 86.3%. Patients who should be Critical or High but were given Medium or Low: 1.50% with the model and rules, against 2.74% with the model alone. If the model is broken and gives Low to half of all cases, the rules bring the miss rate from 50.9% down to 3.0%.
- **Limitation:** the data is synthetic and the labels come from assumptions. Clinical validation has not been done. The system is decision support only. A staff member makes the final decision.

### 8.3 Queue simulation (FCFS vs the new system)
- 200 simulated days, 33,283 patients, 12 doctors, 6 departments. All policies see the same patients and random numbers.
- Average wait, old way (first come, random doctor): 13.5 minutes. New system (priority, AI triage, doctor suggestion): 8.6 minutes.
- Critical patients: 13.0 minutes old way, 3.5 minutes new system.
- Priority alone does not lower the average; it moves waiting from urgent to less urgent patients. The doctor suggestion is what reduces the average.
- **Limitation:** these are simulated results. A real pilot is needed to confirm them.

---

## 9. Notifications, email, and SMS

- **Website notifications:** saved in the database and shown in the app. Real.
- **Email:** if `SMTP_HOST` is set in `backend/.env`, the system sends email through that SMTP server (with STARTTLS by default). Otherwise the message is written to `outbox.log`.
  - Tested with a local SMTP server (aiosmtpd) in the test suite: the message is delivered with the right recipient and body, and a failed connection is logged without crashing the request.
  - Not tested with a real provider (Gmail, etc.). That needs an account and an app password.
- **SMS:** if `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, and `TWILIO_FROM` are set, the system calls the Twilio Messages API. Otherwise every SMS is written to `outbox.log` only.
  - Tested with a local stub that imitates the Twilio API: the request path, the Basic authentication header, and the To, From, and Body fields are checked.
  - Not tested against the real Twilio service. That needs an account with credit and a sender number.
- `outbox.log` is written in the project root folder. Each line has the time, the channel (`sms`, `sms-sent`, `email`, `email-sent`, `sms-failed`, `email-failed`), the recipient, and the text.

## 10. Security

- Passwords are hashed with bcrypt. Plain passwords are never stored.
- Login gives a JWT token that expires (default 480 minutes). The secret key is generated by `make_env.py`.
- Every protected endpoint checks the user's role. Staff endpoints also check the hospital.
- Patients cannot see another patient's token, notifications, or feedback.
- The WebSocket sends ids only.
- Triage overrides are recorded in `triage_audit`.
- `.env` and the outbox log are not in the zip file.

**Not done:** HTTPS (needed for a public server), rate limiting, account lock after failed logins, password reset by email.

---

## 11. Tests

- **Automated (pytest):** 77 tests pass on SQLite and on PostgreSQL. Two more are skipped until the AI models are trained. The notification tests include a local SMTP server and a stub Twilio server. They cover login and roles, booking rules, queue order, triage, rooms and beds, doctor management, analytics, WebSocket events, notifications, feedback, late arrival, profile, CSV report, hospital scope, database migration, and the simulation.
- **Browser tests (Playwright):** 58 checks in six scripts (hospitals, core flow, notifications, profile and report, token management, specialization). These ran against the running website and PostgreSQL. They are not in the zip file.
- **Migration test:** starts from a database without the new columns, checks that data is kept and that the default hospital is assigned.
- **Mutation checks:** a few deliberate bugs were added to the code (for example, removing the aging rule or the timezone fix), and the tests failed as expected.

---

## 12. Setup and run (Windows)

1. Install Python 3.11 or 3.12 (with "Add to PATH") and Node.js LTS. Install PostgreSQL with pgAdmin.
2. Extract the zip. In pgAdmin, create a database named `smart_hospital`.
3. Run `setup.bat` (creates the backend virtual environment, installs libraries, creates `backend\.env` with a random secret key, installs frontend libraries).
4. Edit `backend\.env`: replace `YOUR_PASSWORD` with the PostgreSQL password.
5. Run `init_database.bat` (creates tables and demo data).
6. Run `train_models.bat` (creates the datasets, trains the AI models, runs the simulation, and writes charts to `ml\reports`). Optional, but needed for the AI features.
7. Run `run_backend.bat` and `run_frontend.bat`. Open `http://localhost:5173`.
8. Optional: `run_tests.bat`.

Demo accounts are listed in the main README. Passwords are for demonstration only and must be changed before any real use.

Existing installations: copy the old `backend\.env`, then run `init_database.bat`. The migration adds new columns and keeps the data.

---

## 13. Known limitations and future work

- SMS and email reach a real provider only when the provider settings are filled in. Both paths are tested locally, but not against a real Gmail or Twilio account.
- Walk-in patients have no account, so the same person who visits twice gets two patient records.
- Doctor specialization can be set only when a doctor account is created.
- Reports are CSV only (no PDF).
- Live updates and notifications run in one server process. Several servers would need Redis.
- The wait and triage models use synthetic data and need validation on real records.
- The triage safety rules are a simplified design and need clinical review.
- The system has not been deployed on the internet.
- The system has been tested on Linux (sandbox). The Windows batch scripts are written for Windows but were not run on Windows during development.
- Possible future work: real SMS gateway, real email testing, admin editing of specialization, PDF reports, patient identity matching for walk-ins, mobile app, deployment with HTTPS.

---

## 13a. Response time

`backend/benchmark_api.py` measures the time of common operations (median and 95th percentile) in one process, without a network. Results are in `docs/PERFORMANCE.md`. Login takes about 0.3 s because of bcrypt; the other common operations take between about 3 ms and 40 ms on the measuring machine (1 CPU, Linux sandbox). A real browser on a hospital network will be slower.

---

## 14. Repository layout

```
smart-hospital/
  backend/   FastAPI app (app/routers, app/services, app/models.py), tests/, seed_demo.py, create_admin.py
  frontend/  React app (src/pages, src/components, src/api, src/context)
  ml/        dataset generators, model training, queue simulation, reports/
  docs/      API.md (generated), ARCHITECTURE.md, VIVA_NOTES.md, PERFORMANCE.md, REPORT_OUTLINE.md, this file
  *.bat      Windows scripts: setup, init_database, train_models, run_backend, run_frontend, run_tests
  README.md  Setup and demo steps
```
