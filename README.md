# AI-Based Smart Hospital Queue & Resource Management System

Ye ek web-based hospital system hai. Patient ghar se doctor ki availability aur timing dekh kar **digital token** leta hai,
apni **queue position aur estimated waiting time** (AI se) live dekhta hai. Doctor aur staff apni queue aur doctors manage karte hain.
**AI** waiting time predict karta hai aur patient ki **urgency (triage)** nikalta hai, taake emergency patient aage aa jaye.

## Kya kya hai

| Kaun | Kya kar sakta hai |
|---|---|
| **Patient** | Register/Login, doctors ki timing dekhna, token book/cancel, **live queue** (position, AI wait, range) |
| **Reception** | Walk-in token, queue dekhna/cancel karna, **triage** (vitals + alamaat), priority override |
| **Doctor** | Apni queue, **Next patient**, complete, no-show, triage/override, chutti par jana |
| **Admin** | Staff accounts (API se). Dashboard aur analytics abhi baqi hain (neeche "Abhi baqi") |

**Khaas features:** live updates (WebSocket) | AI wait-time (andaza + 80% range) | AI triage + safety rules + staff override + audit log |
priority queue (aging ke saath, taake Low patient bhooka na mare) | role-based access | model na ho to purane formula/rules par fallback.

## Ab tak ke stages

| Stage | Kya bana |
|---|---|
| 1 | Database tables (PostgreSQL + SQLAlchemy) |
| 2 | Register/Login (JWT, bcrypt), roles |
| 3 | Departments, doctors, schedules, token booking |
| 4 | Queue (FCFS), call-next, complete, no-show |
| 5 | React frontend: login, doctors, booking, my tokens |
| 6 | Live queue page, Doctor panel, Reception panel |
| 7 | WebSocket (turant live updates, auto-reconnect) |
| 8 | AI wait-time prediction |
| 9 | AI triage + priority queue + override + audit log |

**Abhi baqi:** Admin dashboard (charts, doctors/rooms/beds manage karna), resource (bed/room) allocation, FCFS vs AI **simulation** ka muqabla, deployment, final report.

## Tech stack

| Hissa | Technology |
|---|---|
| Frontend | React 19, Vite, Tailwind CSS, React Router |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic, JWT, bcrypt |
| Database | PostgreSQL |
| AI/ML | scikit-learn (Gradient Boosting), pandas, NumPy, joblib, matplotlib |
| Live updates | WebSocket |
| Testing | pytest (35 tests), Playwright se browser testing (development me) |

## Folder structure

    smart-hospital/
     ├── backend/      FastAPI server: app/ (routers, services), tests/, seed_demo.py, create_admin.py
     ├── frontend/     React website: src/pages, components, hooks, context
     ├── ml/           AI: dataset generators, training scripts, reports/
     ├── docs/         ARCHITECTURE.md, API.md, VIVA_NOTES.md
     └── *.bat         Windows ke liye chalane wale scripts

## Pehli baar setup (Windows)

**Pehle ye install hona chahiye:** Python 3.11 ya 3.12 (install me "Add to PATH" tick), Node.js 20.19+ ya 22.12+ (`node -v` se check),
PostgreSQL (pgAdmin ke saath), Git, VS Code.

1. **pgAdmin** kholein: Servers, PostgreSQL, **Databases par right-click, Create, Database**, naam: `smart_hospital`, Save.
2. **`setup.bat`** par double-click. Libraries install hongi (5 se 10 minute). Ye `backend\.env` bhi bana deta hai (login ki `SECRET_KEY` khud random bana deta hai).
3. **`backend\.env`** VS Code me kholein aur `YOUR_PASSWORD` ki jagah apna PostgreSQL password likhein. Save karein.
4. **`init_database.bat`** chalayein. Tables aur demo accounts ban jayenge.
5. **`train_models.bat`** chalayein (2 se 3 minute). Dono AI models train honge.
6. Do jagah chalayein (dono khule rehne chahiye):
   - **`run_backend.bat`**: server, `http://127.0.0.1:8000/docs`
   - **`run_frontend.bat`**: website, **`http://localhost:5173`**

**Agar .bat file na chale, ye commands terminal me (project ke main folder se):**

    cd backend
    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt -r requirements-dev.txt -r ..\ml\requirements.txt
    python make_env.py                (.env banata hai, phir .env me apna PostgreSQL password likhein)
    python create_tables.py
    python seed_demo.py
    cd ..
    python ml\generate_dataset.py
    python ml\train_wait_model.py
    python ml\generate_triage_dataset.py
    python ml\train_triage_model.py
    cd backend
    uvicorn app.main:app --reload

    (naye terminal me)
    cd frontend
    npm install
    npm run dev

## Demo accounts (`seed_demo.py` banata hai, sirf testing ke liye)

| Role | Email | Password |
|---|---|---|
| Doctor | `ahmed@hospital.com` (ya `sara@`, `bilal@`) | `doctor123` |
| Reception | `reception@hospital.com` | `reception123` |
| Admin | `admin@hospital.com` | `admin123` |
| Patient | website par **Register** karke khud banayein | |

Asli admin banane ke liye: `python create_admin.py`. **Demo passwords asli use me kabhi na rakhein.**

## 5 minute ka demo (3 browser/window chahiye)

Ek hi browser me login ek jagah save hota hai, is liye: **Chrome normal** (Reception), **Chrome Incognito** (Patient), **Edge/Firefox** (Doctor).

1. **Patient:** Register, Doctors, **Token book karein** (date: aaj ki), phir **Live queue dekhein**.
2. **Reception:** 2-3 walk-in tokens banayein. Token slip par AI wait aur range nazar aaye gi.
3. **Reception:** ek walk-in par **Triage shuru karein**: oxygen 82, BP 78/50, dhadkan 135, "Saans ki takleef" tick, **Triage karein**.
   Priority **Critical** aaye gi (wajoohat ke saath), aur wo queue me sab se upar aa jaye ga. **Patient ka number live peeche chala jaye ga.**
4. **Doctor:** waiting list me priority ke badges nazar aayenge. **Agla patient bulayein**: Critical wala pehle aaye ga. Complete karein.
5. **Doctor:** kisi patient par **Triage**, phir **Priority badlein** (wajah likh kar). Ye audit log me save hota hai.
6. Patient ki screen par sab kuch bina refresh ke badalta rehta hai.

## Tests

    cd backend
    venv\Scripts\activate
    pip install -r requirements-dev.txt
    python -m pytest -q          (ya run_tests.bat)

35 tests (login/roles, booking rules, queue, triage, WebSocket, AI fallback). Do tests AI models ke baghair skip ho jate hain.
Ye asli database ko haath nahi lagate (apna khali SQLite use karte hain). PostgreSQL par chalane ke liye alag database `smart_hospital_test` banayein
aur `TEST_DATABASE_URL` set karein. Asli `smart_hospital` par ye tests chalne se inkar kar dete hain, taake data na mite.

## Masail aur hal

| Masla | Hal |
|---|---|
| `python` / `npm` is not recognized | Python/Node install nahi ya PATH me nahi. VS Code band karke dobara kholein, phir bhi na chale to dobara install |
| `password authentication failed` | `backend\.env` me password galat hai |
| `database "smart_hospital" does not exist` | pgAdmin me database banayein (Step 1) |
| Website par "Server se connection nahi ho raha" | Backend nahi chal raha: `run_backend.bat` |
| Doctors list khali | `init_database.bat` (ya `python seed_demo.py`) chalayein |
| Booking par "Doctor us din available nahi" / "time khatam" | `python seed_demo.py` dobara chalayein (har din ki schedule add karta hai). Demo timing 8 baje se raat 11 baje hai |
| Live page par "Live connection toot gaya" (narangi dot) | Backend band hai, ya `pip install -r requirements.txt` dobara chalayein (WebSocket library `uvicorn[standard]` me hai) |
| Live page par "AI andaza" nahi aata | `train_models.bat` chalayein, phir backend restart |
| Port 5173 is already in use | Purana frontend terminal band karein (Ctrl + C), phir dobara chalayein |
| Ek browser me doosra login pehle ko nikal deta hai | Incognito ya alag browser use karein |

## Ahem baatein (viva ke liye)

- **Dono AI models synthetic data par hain**, asli patients par nahi. Triage model **clinically validate nahi hua**; ye sirf **decision support** hai, final faisla doctor/nurse ka.
- AI wait-time formula se sirf **lagbhag 11% behtar** hai (MAE 5.83 vs 6.55 minute), is liye range bhi di jati hai. Tafseel: `ml/README.md`.
- Triage me Critical ki **recall 86%** hai, magar Critical ke alarm me se aadhe High patients ke hote hain (precision 47%). Ye jaan boojh kar safety ke liye hai.
- Live updates abhi ek server process me hain (zyada servers ke liye Redis chahiye). Ye "Future Work" hai.
- Zyada notes: `docs/VIVA_NOTES.md`. Design: `docs/ARCHITECTURE.md`. API list: `docs/API.md`.
