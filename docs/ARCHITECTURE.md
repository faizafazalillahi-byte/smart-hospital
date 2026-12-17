# System Architecture

## Overview

    Browser (React)                                  Server
    ┌──────────────────────────┐   REST (JSON)   ┌────────────────────────────────────────┐
    │ Patient / Reception /    │ ──────────────▶ │ FastAPI                                │
    │ Doctor / Admin pages     │                 │  routers: auth, doctors, appointments, │
    │                          │ ◀────────────── │           queue, triage, admin          │
    │  AuthContext (JWT)       │                 │  services: booking, queue, triage,      │
    │  LiveContext (WebSocket) │ ◀═══ WebSocket ═│            wait_model, triage_rules     │
    └──────────────────────────┘  "queue changed" │  realtime: ConnectionManager            │
                                                 └───────┬─────────────────────┬──────────┘
                                                         │ SQLAlchemy          │ joblib
                                                  ┌──────▼──────┐      ┌───────▼────────┐
                                                  │ PostgreSQL  │      │ AI models      │
                                                  │ 14 tables   │      │ (ml/trained_   │
                                                  └─────────────┘      │  models/*.joblib)
                                                                       └────────────────┘

## Layers

| Layer | What it contains | Where |
|---|---|---|
| Presentation | React pages and components | `frontend/src` |
| API | Routers (HTTP endpoints), Pydantic validation, role checks | `backend/app/routers`, `schemas.py`, `deps.py` |
| Business logic | Booking rules, queue ordering, triage, wait estimate | `backend/app/services` |
| Data | SQLAlchemy models | `backend/app/models.py` |
| AI | Training scripts and trained models | `ml/` |

## Database (14 tables)

| Table | Purpose |
|---|---|
| `users` | Login accounts (patient, doctor, reception, admin), password hash |
| `patients` | Patient details (age, gender, phone). The `user_id` is empty for walk-in patients |
| `departments` | Departments |
| `resources` | Rooms and beds (status: available, occupied, maintenance) |
| `doctors` | Doctor profile (department, room, average consultation time, available or not) |
| `doctor_schedules` | Timing for each day, and `max_patients` |
| `appointments` | Token and queue entry: `token_no`, `status`, `priority`, `called_at`, `completed_at` |
| `triage_records` | Vitals and symptoms |
| `triage_audit` | Triage and override log: who, when, which priority, and why |
| `bed_assignments` | Which patient (token) was on which bed, when it was given, and when it was released (`released_at` empty = still on the bed) |

Relations: `doctors.user_id -> users`, `appointments.patient_id -> patients`, `appointments.doctor_id -> doctors`,
`triage_*.appointment_id -> appointments`.

Appointment status: `waiting -> in_consultation -> completed`, or `cancelled` / `no_show`.

## Booking rules (`services/booking.py`)

The doctor is available | the day has a schedule | the date is not in the past and is at most 14 days ahead | today's hours have not ended |
`max_patients` is not full | one patient has only one token per doctor per day.
Token number = highest token of that day + 1 (cancelled tokens are not reused). The doctor's row is locked (`with_for_update`), so two people cannot get the same token number.

## Queue order (`services/queue.py`)

1. **Critical (1)**, then **High (2)**: by token number.
2. **Medium (3) and Low (4)**: `score = priority x 10 + token_no`. A Low patient is not stuck forever (a Medium patient who arrives more than 10 tokens later cannot overtake them).
3. If triage has not been done, the priority is 3 (Medium), which is FCFS.

`call-next` and the queue position both use **the same `sort_key`**, so the patient shown at position 1 is the one who is called.

## Live updates (WebSocket)

After a **database commit**, the server sends only a short message: `{"event": "queue" | "doctor", "doctor_id": 1}` (no patient data).
When the browser gets the message, it fetches its own data again through the REST API (login and role checks apply there).
If the connection drops, the browser reconnects after gaps of 1, 2, 4 ... seconds (up to 10 seconds). Backup check (safety net): every 30 seconds while the WebSocket is connected, every 5 seconds when it is not.

## Resource allocation (rooms, beds, doctors)

- **Room:** one room can be assigned to only one doctor (admin, Doctors tab). A room that is assigned to a doctor cannot be deleted.
- **Doctor hours:** the admin sets hours for each day with **Edit schedule** in the Doctors tab, including `max_patients` (one day or every day). A doctor without hours cannot be booked.
- **Bed:** reception, doctors and admins give a free bed to a patient who is waiting or in consultation today. The bed row is locked (`with_for_update`), so one bed cannot go to two patients. One patient has one bed at a time. A bed with a patient cannot be set to maintenance. A bed with history is set to maintenance, not deleted.
- **Doctor suggestion (greedy):** `GET /queue/suggest-doctor` calculates, for each available doctor, "how long would a new patient wait" (AI estimate or formula), and sorts by the shortest wait first. Doctors on leave or with bookings closed are placed last, with the reason.
- **Resource table:** the admin dashboard counts beds and rooms (free, occupied, maintenance).

## Analytics (admin dashboard, `GET /analytics/overview`)

Today's tokens (waiting, in consultation, completed, no-show, cancelled; online or walk-in), the actual average consultation time, the walk-in wait, a chart for the last 7, 14 or 30 days, the hours when patients were called, each doctor's utilization, the priority mix, and **AI oversight** (how often staff changed the AI's decision, and whether they made it more or less urgent).

An important detail: `created_at` is saved in UTC, but `called_at` and `completed_at` are saved in the server's local time. To calculate the walk-in wait, the UTC and local offset (about 15 minutes) is added. Without this, a server in Pakistan (UTC+5) would show waits 5 hours too long. `tests/test_admin_resources.py` tests this with a different time zone.

## How the AI is used

**Wait time:** features from the live queue (`patients_ahead`, `serving_elapsed`, `recent_pace`, ...) -> Gradient Boosting -> estimate + 10% / 90% range.
A patient further back never gets a shorter estimate than the patient in front. If the model is missing, the formula `(patients inside and waiting before you) x doctor's average` is used.

**Triage:** vitals + symptoms + age -> model probabilities -> the **cost matrix** chooses the priority with the lowest expected loss ->
**safety rules** (the more urgent result wins) -> staff can **override** (with a reason, logged in the audit table).
If the model is missing, only the rules are used (if no rule applies, Medium).

## Security

- Passwords are stored as **bcrypt** hashes, never as plain text. Login returns a **JWT** token with an expiry time.
- **Role-based access** on every protected API. A patient cannot make themselves an admin (the role is fixed to `patient` at registration).
- `.env` (password and secret key) is not uploaded to GitHub (`.gitignore`).
- The WebSocket never sends private patient data.
- Every triage change is recorded in `triage_audit` (who, when, what).
- Tests never touch the real database.

## Limits and future work

- Both AI models use synthetic data. The triage model is not clinically validated.
- The WebSocket manager works for one server process. For several servers, Redis Pub/Sub is needed.
- The patient's check-in time (`arrived_at`) is not saved. This is needed to train the wait-time model on real data.
- SMS gateway connection and deployment are still open. The FCFS vs new-system comparison is done with the simulation in `ml/simulate_queue.py` (not on a real hospital).
- Possible future work: mobile app, wearable vitals, voice check-in.
