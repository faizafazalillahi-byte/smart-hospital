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
                                                  │ 14 tables   │      │ (ml/trained_   │
                                                  └─────────────┘      │  models/*.joblib)
                                                                       └────────────────┘

## Layers

| Layer | Kya hai | Kahan |
|---|---|---|
| Presentation | React pages, components | `frontend/src` |
| API | Routers (HTTP endpoints), Pydantic validation, role checks | `backend/app/routers`, `schemas.py`, `deps.py` |
| Business logic | Booking rules, queue ordering, triage, wait estimate | `backend/app/services` |
| Data | SQLAlchemy models | `backend/app/models.py` |
| AI | Training scripts aur trained models | `ml/` |

## Database (14 tables)

| Table | Kaam |
|---|---|
| `users` | Login accounts (patient, doctor, reception, admin), password hash |
| `patients` | Patient ki tafseel (umar, gender, phone). Walk-in ka `user_id` khali hota hai |
| `departments` | Departments |
| `resources` | Rooms aur beds (status: available, occupied, maintenance) |
| `doctors` | Doctor profile (department, room, average consult time, available hai ya nahi) |
| `doctor_schedules` | Har din ki timing aur `max_patients` |
| `appointments` | Token + queue entry: `token_no`, `status`, `priority`, `called_at`, `completed_at` |
| `triage_records` | Vitals aur alamaat |
| `triage_audit` | Triage/override ka hisaab: kis ne, kab, kya priority, wajah |
| `bed_assignments` | Kis bed par kaun sa patient (token), kab diya, kab khali kiya (`released_at` khali = abhi bed par hai) |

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

## Resource allocation (rooms, beds, doctors)

- **Room:** ek room ek hi doctor ko mil sakta hai (admin Doctors tab se). Room kisi doctor ke paas ho to delete nahi hota.
- **Doctor ki timing:** admin Doctors tab me **Edit schedule** se din ke hisab se timing aur `max_patients` set karta hai (ek din ya har din). Timing ke baghair doctor book nahi hota.
- **Bed:** reception/doctor/admin khali bed ko aaj ke maujooda (waiting ya consultation wale) patient ko dete hain. Bed ki row lock hoti hai (`with_for_update`), taake ek bed do patients ko na mile. Ek patient ke paas ek hi bed. Bhara hua bed maintenance par nahi ja sakta. History wale bed ko delete nahi, maintenance par rakhte hain.
- **Doctor ka mashwara (greedy):** `GET /queue/suggest-doctor`: har available doctor ke liye "naya patient aaye to kitna wait" (AI andaza ya formula) nikal kar sab se kam wala sab se upar. Chutti par ya booking band wale peeche, wajah ke saath.
- **Resource table ka asar:** admin ka dashboard beds/rooms ki ginti (khali, bhare, maintenance) dikhata hai.

## Analytics (admin dashboard, `GET /analytics/overview`)

Aaj ke tokens (waiting/andar/complete/no-show/cancel, online ya walk-in), consultation ka asal average, walk-in ka intezar, pichle 7/14/30 din ka chart, kis ghante me patients bulaye gaye, har doctor ki masroofiyat, priority ka hissa, aur **AI par nigrani** (kitni dafa staff ne AI ka faisla badla, aur zyada ya kam urgent kiya).

Ek zaroori tafseel: `created_at` UTC me save hota hai jabke `called_at`/`completed_at` server ke local waqt me. Walk-in ka intezar nikalne ke liye UTC aur local ka farq (15 minute ke qareeb) joda jata hai. Ye bina test ke chhoot jata to Pakistan (UTC+5) me intezar 5 ghante zyada aata. `tests/test_admin_resources.py` me ye alag time zone me test hota hai.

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
- Notifications (SMS/Email) aur deployment baqi hain. FCFS vs naye system ka muqabla `ml/simulate_queue.py` me simulation se kiya gaya hai (asli hospital par nahi).
- Mobile app, multi-hospital, wearable vitals, voice check-in.
