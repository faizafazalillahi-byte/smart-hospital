# AI-Based Smart Hospital Queue & Resource Management System

A web-based hospital system. Patients book a **digital token** from home after checking a doctor's availability and hours, and follow their **queue position and estimated waiting time** live (using AI). Doctors and staff manage their queues and doctors.
The **AI** predicts the waiting time and assigns each patient an **urgency level (triage)**, so emergency patients are seen first.

The website is in English (screens, buttons, error messages). This guide is in English too, and button names match what is shown on the website.

## Who does what

| User | What they can do |
|---|---|
| **Patient** | Register and log in, view doctor timings, book and cancel tokens, follow the **live queue** (position, AI wait, range) |
| **Reception** | Walk-in tokens, the **"shortest wait" doctor suggestion**, queue, **triage** (vitals and symptoms), priority override, assign and release **beds** |
| **Doctor** | Own queue, **call next patient**, complete, no-show, triage and override, go on leave |
| **Admin** | **Dashboard** (today's numbers, charts, doctor utilization, AI oversight), **manage doctors** (new doctor, room, average time, **timings / schedule**), **rooms and beds**, staff accounts |

**Key features:** live updates (WebSocket), AI wait time (estimate + 80% range), AI triage + safety rules + staff override + audit log, priority queue (with aging, so Low-priority patients are not stuck forever), doctor suggestion (greedy) and bed management, admin analytics, FCFS vs new-system simulation, role-based access, fallback to the old formula and rules if a model file is missing.

## Documentation

- `docs/OVERVIEW.md`: short project overview
- `docs/LEARNING_ROADMAP.md`: what to learn, in order
- `docs/PROJECT_DOCUMENTATION.md`: full technical documentation

## Build stages

| Stage | What was built |
|---|---|
| 1 | Database tables (PostgreSQL + SQLAlchemy) |
| 2 | Register and login (JWT, bcrypt), roles |
| 3 | Departments, doctors, schedules, token booking |
| 4 | Queue (FCFS), call next, complete, no-show |
| 5 | React frontend: login, doctors, booking, my tokens |
| 6 | Live queue page, doctor panel, reception panel |
| 7 | WebSocket (instant live updates, auto-reconnect) |
| 8 | AI wait-time prediction |
| 9 | AI triage, priority queue, override, audit log |
| 10 | Admin dashboard (charts, analytics), rooms and beds, doctor management, doctor suggestion |
| 11 | Simulation: old way (FCFS) vs new system (graphs and tables for the report) |
| 12 | Multiple hospitals |
| 13 | Notifications, feedback, late arrival, doctor notices, profile, CSV report |
| 14 | Admin Tokens and Patients tab |
| 15 | Email and SMS adapters, response time benchmark, doctor specialization edit |

**Still open:** connecting a real SMS gateway (needs an account), deployment, the final report and slides. Notifications, feedback, profile and CSV report are done (see Stage 13 below).

## Tech stack

| Part | Technology |
|---|---|
| Frontend | React 19, Vite, Tailwind CSS, React Router |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic, JWT, bcrypt |
| Database | PostgreSQL |
| AI / ML | scikit-learn (Gradient Boosting), pandas, NumPy, joblib, matplotlib |
| Live updates | WebSocket |
| Testing | pytest (77 tests) |

## Folder structure

    smart-hospital/
     ├── backend/      FastAPI server: app/ (routers, services), tests/, seed_demo.py, create_admin.py
     ├── frontend/     React website: src/pages, components, hooks, context
     ├── ml/           AI: dataset generators, training scripts, reports/
     ├── docs/         ARCHITECTURE.md, API.md, VIVA_NOTES.md and other documents
     └── *.bat         Windows scripts for setup and running

## First-time setup (Windows)

**Install these first:** Python 3.11 or 3.12 (tick "Add to PATH" during install), Node.js 20.19+ or 22.12+ (check with `node -v`), PostgreSQL (with pgAdmin), Git, VS Code.

1. Open **pgAdmin**: Servers, PostgreSQL, **right-click Databases, Create, Database**, name: `smart_hospital`, Save.
2. Double-click **`setup.bat`**. Libraries are installed (5 to 10 minutes). It also creates `backend\.env` (the login `SECRET_KEY` is generated randomly).
3. Open **`backend\.env`** in VS Code, replace `YOUR_PASSWORD` with your PostgreSQL password, and save.
4. Run **`init_database.bat`**. Tables and demo accounts are created.
5. Run **`train_models.bat`** (2 to 3 minutes). Both AI models are trained and the simulation runs (graphs go to `ml\reports`).
6. Start two windows (both must stay open):
   - **`run_backend.bat`**: server, `http://127.0.0.1:8000/docs`
   - **`run_frontend.bat`**: website, **`http://localhost:5173`**

**If the .bat files do not work, run these commands in a terminal from the project's main folder:**

    cd backend
    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt -r requirements-dev.txt -r ..\ml\requirements.txt
    python make_env.py                (creates .env; then write your PostgreSQL password in .env)
    python create_tables.py
    python seed_demo.py
    cd ..
    python ml\generate_dataset.py
    python ml\train_wait_model.py
    python ml\generate_triage_dataset.py
    python ml\train_triage_model.py
    python ml\simulate_queue.py
    cd backend
    uvicorn app.main:app --reload

    (in a new terminal)
    cd frontend
    npm install
    npm run dev

## Demo accounts (created by `seed_demo.py`, for testing only)

| Role | Email | Password |
|---|---|---|
| Doctor | `ahmed@hospital.com` (or `sara@`, `bilal@`) | `doctor123` |
| Reception | `reception@hospital.com` | `reception123` |
| Admin | `admin@hospital.com` | `admin123` |
| Patient | Register on the website | |

To create a real admin: `python create_admin.py`. **Never use the demo passwords in real use.**

## 5-minute demo (you need 3 browser windows)

One browser keeps one login, so use: **Chrome normal** (reception), **Chrome Incognito** (patient), **Edge or Firefox** (doctor).

1. **Patient:** Register, Doctors, **Book a token** (date: today), then **View live queue**.
2. **Reception:** issue 2 or 3 walk-in tokens. The token slip shows the AI wait and range. Under the doctor menu, a **"Shortest wait"** suggestion appears (another doctor, with wait time, can be chosen in one click).
3. **Reception:** on one walk-in, click **Start triage** (or **Triage** in the queue): oxygen 82, BP 78/50, heart rate 135, tick "Shortness of breath", click **Run triage**.
   The priority will be **Critical** (with reasons), and that patient moves to the top of the queue. **The patient's number on the live page moves back.**
4. **Doctor:** the waiting list shows priority badges. Click **Call next patient**: the Critical patient is called first. Then click **Complete consultation**.
5. **Doctor:** on a patient, click **Triage**, then **Change priority** (enter a reason). This is saved in the audit log.
6. **Reception:** under **Beds**, assign a free bed to the Critical patient (**Assign bed**).
7. **Admin** (`admin@hospital.com`): **Overview** shows today's numbers, charts and AI oversight. **Rooms & Beds** shows an occupied bed live (you can click **Release** there). **Doctors**: create a new doctor, assign a room, and set hours with **Edit schedule** (a patient cannot book a doctor with no hours). **Users**: create a new reception account.
8. On the patient's screen, everything updates live without a refresh.

## Tests

    cd backend
    venv\Scripts\activate
    pip install -r requirements-dev.txt
    python -m pytest -q          (or run_tests.bat)

77 tests cover login and roles, hospital scope, notifications, feedback, booking rules, queue, triage, beds and rooms, doctor management, analytics, WebSocket, AI fallback and the simulation. Two tests are skipped when the AI models are not trained.
The tests do not touch the real database (they use a separate SQLite file). To run them on PostgreSQL, create a separate database `smart_hospital_test` and set `TEST_DATABASE_URL`. The tests refuse to run on a database whose name does not contain "test", so real data is not deleted.

## Problems and fixes

| Problem | Fix |
|---|---|
| `python` / `npm` is not recognized | Python or Node.js is not installed or not on PATH. Close and reopen VS Code. If it still fails, reinstall |
| `password authentication failed` | The password in `backend\.env` is wrong |
| `database "smart_hospital" does not exist` | Create the database in pgAdmin (step 1) |
| Website shows "Cannot connect to the server" | The backend is not running: run `run_backend.bat` |
| Doctors list is empty | Run `init_database.bat` (or `python seed_demo.py`) |
| Booking says "The doctor is not available on that day" or "The doctor's hours for today are over" | Run `python seed_demo.py` again (it adds the daily schedule). Demo hours are 8:00 to 23:00 |
| Live page shows "Live connection lost" (orange dot) | The backend is down, or run `pip install -r requirements.txt` again (the WebSocket library is in `uvicorn[standard]`) |
| Live page does not show "AI estimate" | Run `train_models.bat`, then restart the backend |
| Port 5173 is already in use | Close the old frontend window (Ctrl + C), then start it again |
| A second login in the same browser logs out the first | Use Incognito or a different browser |

## Important points (for viva)

- **Both AI models use synthetic data**, not real patients. The triage model has **not been clinically validated**. It is decision support only; the final decision is made by the doctor or nurse.
- The AI wait-time estimate is only **about 11% better** than the formula (MAE 5.83 vs 6.55 minutes), so a range is shown too. Details: `ml/README.md`.
- Triage **recall for Critical patients is 86%**, but about half of the patients flagged Critical are High patients (precision 47%). This is a deliberate safety choice.
- **Simulation result:** in the new system, the average wait is 36% lower and the Critical wait is 73% lower (13.0 down to 3.5 minutes). However, a priority queue alone does not lower the average wait, and it increases the wait for Low-priority patients. This is simulated; the assumptions are in `ml/README.md`.
- Admin dashboard: "walk-in wait" counts only walk-in patients (the arrival time of online tokens is not recorded). "Utilization" = time spent in consultation / scheduled time so far.
- Live updates run in one server process (several servers would need Redis). This is future work.
- More notes: `docs/VIVA_NOTES.md`. Design: `docs/ARCHITECTURE.md`. API list: `docs/API.md`.

## Multiple hospitals (Stage 12)

One platform can run several hospitals. Each hospital has its own doctors, rooms, beds and staff. Patients see the doctors of all hospitals on one website (filter by hospital).

| Role | What they can do |
|---|---|
| **Platform admin** (`super_admin`) | Create a hospital, create its admin, open or close a hospital. Overview of all hospitals |
| **Hospital admin** (`admin`) | Only their own hospital's doctors, rooms and beds, staff, tokens and dashboard |
| **Reception / Doctor** | Only their own hospital's queue, tokens and beds |
| **Patient** | Book a token at any open hospital |

A closed hospital does not accept bookings, and its doctors do not appear in the public list.

Demo accounts (created by `seed_demo.py`): platform admin `platform@hospital.com` / `platform123`; Demo Hospital Daska: `admin@hospital.com` / `admin123`, `reception@hospital.com` / `reception123`; Demo Clinic Daska: `admin@clinic.com` / `admin123`, `reception@clinic.com` / `reception123`.

**Existing database:** `create_tables.py` or server start-up runs `app/migrate.py`. It adds the new `hospital_id` columns to an existing database and assigns old data to a default hospital. No data is deleted.

## Notifications, feedback, profile and report (Stage 13)

| Feature | Where | How it works |
|---|---|---|
| **Website notifications** | **Notifications** button in the navbar (with a count) | Sent when a token is booked, when the patient's turn is approaching, when it is their turn, for a doctor's delay or emergency notice, and to staff for late arrivals. Refreshed every 10 seconds, and instantly over WebSocket |
| **Turn approaching** | Patient's live page | Position 2 shows "Your turn is approaching"; position 1 shows "You are next" |
| **Late arrival** | Patient's live page, **Running late?** | The patient can report 5 to 30 minutes late. Hospital staff get a notification |
| **Doctor delay / emergency** | Doctor panel, **Notice to patients** | All patients in the queue and hospital staff get a notification, and the notice appears on the patients' live pages |
| **Feedback** | **My Tokens**, completed token, **Rate visit** | One feedback per visit. The admin dashboard shows the average rating and recent comments |
| **Patient profile** | **Profile** in the navbar | Name, age, gender and phone can be changed (email is fixed, it is the login) |
| **Doctor specialization** | Admin, Doctors tab, when creating a doctor | Shown in the doctors list |
| **CSV report** | Admin dashboard, **Download CSV** | Hospital's tokens (date, doctor, patient, source, status, times) |

### Email and SMS (what is real and what is simulated)

* **Website notifications: complete.** They are saved in the database and shown in the app.
* **Email:** if `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` and `SMTP_FROM` are set in `.env`, email is sent through that server. Without SMTP, the message is written to `outbox.log`. A real SMTP server has not been tested yet.
* **SMS: real SMS is not sent yet.** An SMS gateway (for example Twilio) needs an account and credit. Every SMS is written to `outbox.log`, so you can see what would have been sent. A gateway can be connected in `app/services/notifications.py` (`send_sms`).

These features run in one server process (WebSocket and notifications). Several servers would need Redis, and a real SMS gateway is future work.

## Admin: Tokens and Patients (Stage 14)

The admin dashboard has a **Tokens & Patients** tab: list tokens for any date, cancel a waiting token, and list the hospital's patients with their visit counts.

**Known limitation (write it in the report):** walk-in patients have no login, so each walk-in token creates a new patient record. If the same person comes twice as a walk-in, two separate records are created. Online patients (who have a login) keep one record. This applies only to walk-ins. A real system should match patients by national ID or phone number.

## Email, SMS and response time (Stage 15)

- **Email:** set `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` and `SMTP_FROM` in `backend/.env` to send real email (for example with a Gmail app password). If left empty, email is written to `outbox.log`.
- **SMS:** set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` and `TWILIO_FROM` to send real SMS through Twilio. If left empty, SMS is written to `outbox.log`.
- Example lines for both are in `backend/.env.example` (as comments).
- Both paths are tested in the test suite with local servers. A real Gmail or Twilio account has not been tested yet.

**Response time:** activate the venv in the `backend` folder and run `python benchmark_api.py`. Results are saved to `docs\PERFORMANCE.md`.

## Daska hospitals (for the demo)

The proposal says the demo will use "selected hospitals in Daska". `backend/data/daska_hospitals.json` lists the hospitals found in online sources. **This is not a complete list.** Sources disagree on addresses and phone numbers, so each entry lists its sources and any conflicts.

Before use, confirm each entry (government lists, Google Maps, and a call or visit to the hospital). If an entry is not confirmed, set `"include": false`.

To import (in the backend folder, venv active):

    python import_hospitals.py

Each hospital gets one room, three beds, one admin, one reception account and one **Demo Doctor**. The demo doctors are not real doctors. The demo login format is printed by the script. Get the supervisor's permission before using real hospital names in the demo.
