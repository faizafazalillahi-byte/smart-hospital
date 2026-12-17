# Smart Hospital Queue System: Overview

Note: This document was drafted with AI assistance (Claude). The team checked it against the code.

## What it does

Patients book a digital token for an OPD doctor, see their live queue position and an estimated wait, and get notifications. Hospital staff manage doctors, the queue, triage, and beds. The platform supports several hospitals.

## Users

| Role | Main actions |
|---|---|
| Patient | Register, book a token, see live queue, report late, rate visit, edit profile |
| Reception | Walk-in token, triage, assign or release beds, cancel a token |
| Doctor | Call next patient, complete, no-show, post delay or emergency notice, set own hours |
| Hospital admin | Dashboard, doctors, rooms and beds, staff, tokens and patients, CSV report |
| Platform admin | Create hospitals and hospital admins, open or close hospitals |

## Main features

- Token booking with checks: hospital open, doctor hours, daily capacity, no duplicate token on the same day.
- Live queue over WebSocket, with a polling backup.
- Queue order: Critical and High first, then Medium and Low (with aging, so Low patients are not stuck forever).
- Triage: safety rules plus an AI model. Staff can change the priority, and the change is logged.
- AI wait-time estimate with a range (for example "about 23 to 44 minutes").
- Notifications: website (bell icon), email (only if SMTP is set), SMS (only if Twilio is set; otherwise written to `outbox.log`).
- Feedback after a completed visit, late-arrival report, doctor delay notice.
- Rooms and beds, doctor management, dashboard charts, CSV export.

## How a token is booked

1. Patient picks a hospital, doctor, and date on the website.
2. The server checks the hospital, the doctor's hours, the daily capacity, and duplicates.
3. The server gives the next token number (the doctor's row is locked, so numbers do not clash).
4. The token is saved and a notification is created.
5. The patient sees the token and can open the live queue.

## Technology

| Part | Technology |
|---|---|
| Frontend | React, Vite, Tailwind CSS, React Router |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic |
| Database | PostgreSQL (14 tables) |
| Login and security | JWT tokens, bcrypt password hashing, role checks |
| Live updates | WebSocket |
| AI | scikit-learn (Gradient Boosting, cost-sensitive triage), pandas, NumPy, joblib |
| Tests | pytest, Playwright (browser checks, not in the zip) |

## Folder structure

```
backend/   FastAPI app, tests, seed and import scripts
frontend/  React website
ml/        dataset generators, model training, queue simulation, reports
docs/      this overview, project documentation, API list, performance, viva notes
*.bat      Windows scripts for setup, database, models, and running
```

## How to run

See `README.md`. In short: run `setup.bat`, set the database password in `backend\.env`, run `init_database.bat` and `train_models.bat`, then run `run_backend.bat` and `run_frontend.bat`.

## Test status (last full run)

- pytest: 77 tests pass on SQLite and PostgreSQL. 2 more are skipped until the AI models are trained.
- Browser checks: 58 checks in 6 scripts, no console errors.

## AI parts (short)

- Wait-time model: about 11% lower error than the old formula on test data (5.83 vs 6.55 minutes MAE).
- Triage: safety rules plus a model. Critical patients missed: 1.50% with rules, 2.74% without.
- Queue simulation: average wait 13.5 minutes (old way) against 8.6 minutes (new system) on 33,283 simulated patients.
- All AI training data is synthetic.

## Known limits

- SMS and email are tested only locally. They have not been sent through a real Twilio or Gmail account.
- No real hospital pilot has been done. The Daska hospital list is incomplete and must be confirmed.
- Triage rules are a simplified student design, not a clinical guideline.
- Walk-in patients have no login, so each walk-in visit creates a new patient record.
- There is no pause-queue feature for emergencies. Emergencies are handled by priority and by notices.
- Runs on one server process (live updates would need Redis for several servers).
