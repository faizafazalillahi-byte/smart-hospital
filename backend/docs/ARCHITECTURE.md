# System Architecture

## Bari tasveer

    Browser (React)                                  Server
    ┌──────────────────────────┐   REST (JSON)   ┌────────────────────────────────────────┐
    │ Patient / Reception /    │ ──────────────▶ │ FastAPI                                │
    │ Doctor / Admin pages     │                 │  routers: auth, doctors, appointments, │
    │                          │ ◀────────────── │           queue, triage, admin          │
    │  AuthContext (JWT)       │                 │  services: booking, queue, triage,      │
    │  LiveContext (WebSocket) │ ◀═══ WebSocket ═│            wait_model, triage_rules     │
    └──────────────────────────┘  "queue badli"  │  realtime: ConnectionManager            │
                                                 └───────┬─────────────────────┬──────────┘
                                                         │ SQLAlchemy          │ joblib
                                                  ┌──────▼──────┐      ┌───────▼────────┐
                                                  │ PostgreSQL  │      │ AI models      │
                                                  │ 9 tables    │      │ (backend/ml/   │
                                                  └─────────────┘      │  trained_models)
                                                                       └────────────────┘

## Layers

| Layer | Kya hai | Kahan |
|---|---|---|
| Presentation | React pages, components | `frontend/src` |
| API | Routers (HTTP endpoints), Pydantic validation, role checks | `backend/app/routers`, `schemas.py`, `deps.py` |
| Business logic | Booking rules, queue ordering, triage, wait estimate | `backend/app/services` |
| Data | SQLAlchemy models | `backend/app/models.py` |
| AI | Training scripts aur trained models | `backend/ml/` |

## Database (9 tables)

| Table | Kaam |
|---|---|
| `users` | Login accounts (patient, doctor, reception, admin), password hash |
| `patients` | Patient ki tafseel (umar, gender, phone). Walk-in ka `user_id` khali hota hai |
| `departments` | Departments |
| `resources` | Rooms aur beds |
| `doctors` | Doctor profile (department, room, average consult time, available hai ya nahi) |
| `doctor_schedules` | Har din ki timing aur `max_patients` |
| `appointments` | Token + queue entry: `token_no`, `status`, `priority`, `called_at`, `completed_at` |
| `triage_records` | Vitals aur alamaat |
| `triage_audit` | Triage/override ka hisaab: kis ne, kab, kya priority, wajah |

Rishte: `doctors.user_id -> users`, `appointments.patient_id -> patients`, `appointments.doctor_id -> doctors`,
`triage_*.appointment_id -> appointments`.

Appointment ki status: `waiting -> in_consultation -> completed`, ya `cancelled` / `no_show`.

## Token booking ke qawaid (`services/booking.py`)

Doctor `is_available` ho | us din ki schedule ho | date purani na ho aur 14 din se zyada door na ho | aaj ka time khatam na hua ho |
`max_patients` na bhara ho | ek patient ka ek doctor ke saath ek din me ek hi token.
Token number = us din ka sabse bada token + 1 (cancel hue tokens dobara use nahi hote). Doctor ki row lock hoti hai (`with_for_update`), taake do log ek hi token number na len.

## Queue ki tarteeb (`services/queue.py`)

1. **Critical (1)**, phir **High (2)**: token ki tarteeb.
2. **Medium (3) aur Low (4)**: `score = priority x 10 + token_no`. Is se Low patient bhooka nahi marta (Medium patient jo us ke baad 10 se zyada token par aaye, aage nahi ja sakta).
3. Triage na hui ho to priority 3 (Medium), yaani FCFS.

`call-next` aur queue ki position dono **ek hi `sort_key`** use karte hain, is liye jo position 1 par nazar aata hai wahi bulaya jata hai.

## Live updates (WebSocket)

Server sirf chhota paigham bhejta hai: `{"event": "queue" | "doctor", "doctor_id": 1}` (koi patient data nahi), **database commit ke baad**.
Browser paigham milte hi REST API se apna data dobara le leta hai (wahan login aur role ka check hota hai).
Connection tootne par browser 1, 2, 4... (zyada se zyada 10) second ke gap se dobara jurta hai. Backup (safety net): WebSocket chal raha ho to har 30 second me ek baar check, band ho to har 5 second me.

## AI ka istemal

**Wait-time:** features live queue se (`patients_ahead`, `serving_elapsed`, `recent_pace`, ...) -> Gradient Boosting -> andaza + 10%/90% range.
Peeche wale patient ka andaza aage wale se kam nahi hota. Model na ho to formula `(andar wale + pehle waiting) x doctor ka average`.

**Triage:** vitals + alamaat + umar -> model ke probabilities -> **cost matrix** se kam se kam nuqsan wali priority ->
**safety rules** (zyada urgent wali jeetti hai) -> staff **override** kar sakta hai (wajah ke saath, audit log).
Model na ho to sirf rules (rule na lage to Medium).

## Security

- Password **bcrypt** hash me, kabhi plain text nahi. Login **JWT** token se, expiry ke saath.
- **Role-based access** har protected API par. Patient khud ko admin nahi bana sakta (register me role fix `patient`).
- `.env` (password, secret key) GitHub par nahi jata (`.gitignore`).
- WebSocket me patient ka private data nahi guzarta.
- Triage ki har tabdeeli `triage_audit` me (kis ne, kab, kya).
- Tests asli database ko nahi chhute.

## Hadood aur Future Work

- Dono AI models synthetic data par; triage clinically validate nahi.
- WebSocket manager ek server process ke liye. Zyada servers ke liye Redis Pub/Sub.
- Patient ka check-in waqt (`arrived_at`) save nahi hota; asli data par wait-time model train karne ke liye zaroori hoga.
- Admin dashboard/analytics, bed/room allocation, notifications (SMS/Email), deployment baqi hain.
- Mobile app, multi-hospital, wearable vitals, voice check-in.
