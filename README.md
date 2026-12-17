# AI-Based Smart Hospital Queue & Resource Management System

Ye ek web-based hospital system hai. Patient ghar se doctor ki availability aur timing dekh kar **digital token** leta hai,
apni **queue position aur estimated waiting time** (AI se) live dekhta hai. Doctor aur staff apni queue aur doctors manage karte hain.
**AI** waiting time predict karta hai aur patient ki **urgency (triage)** nikalta hai, taake emergency patient aage aa jaye.

**Website ki zubaan English hai** (screens, buttons, error messages). Ye guide (README, docs) Roman Urdu me hai, aur buttons ke naam wahi hain jo website par nazar aate hain.

## Kya kya hai

| Kaun | Kya kar sakta hai |
|---|---|
| **Patient** | Register/Login, doctors ki timing dekhna, token book/cancel, **live queue** (position, AI wait, range) |
| **Reception** | Walk-in token, **"sab se kam intezar wala doctor" ka mashwara**, queue, **triage** (vitals + alamaat), priority override, **beds** dena/khali karna |
| **Doctor** | Apni queue, **Next patient**, complete, no-show, triage/override, chutti par jana |
| **Admin** | **Dashboard** (aaj ke numbers, charts, doctors ki masroofiyat, AI par nigrani), **doctors manage** karna (naya doctor, room, average waqt, **timing / schedule**), **rooms aur beds**, staff accounts |

**Khaas features:** live updates (WebSocket) | AI wait-time (andaza + 80% range) | AI triage + safety rules + staff override + audit log |
priority queue (aging ke saath, taake Low patient bhooka na mare) | doctor ka mashwara (greedy) aur beds ka intezam | admin analytics | FCFS vs naye system ka simulation | role-based access | model na ho to purane formula/rules par fallback.

## Documentation

- `docs/OVERVIEW.md`: short project overview (English)
- `docs/LEARNING_ROADMAP.md`: what to learn, in order (Roman Urdu)
- `docs/PROJECT_DOCUMENTATION.md`: full technical documentation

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
| 10 | Admin dashboard (charts, analytics), rooms/beds, doctor management, doctor ka mashwara |
| 11 | Simulation: purana tareeqa (FCFS) vs naya system (graphs aur tables report ke liye) |

**Abhi baqi:** SMS gateway ko asal se jorna (account chahiye), deployment, final report aur PPT. Notifications, feedback, profile aur CSV report ho chuke hain (neeche Stage 13).

## Tech stack

| Hissa | Technology |
|---|---|
| Frontend | React 19, Vite, Tailwind CSS, React Router |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic, JWT, bcrypt |
| Database | PostgreSQL |
| AI/ML | scikit-learn (Gradient Boosting), pandas, NumPy, joblib, matplotlib |
| Live updates | WebSocket |
| Testing | pytest (77 tests) |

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
5. **`train_models.bat`** chalayein (2 se 3 minute). Dono AI models train honge aur simulation chalegi (graphs `ml\reports` me).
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
    python ml\simulate_queue.py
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

1. **Patient:** Register, Doctors, **Book a token** (date: aaj ki), phir **View live queue**.
2. **Reception:** 2-3 walk-in tokens banayein. Token slip par AI wait aur range nazar aaye gi, aur doctor ke menu ke neeche **"Shortest wait"** ka mashwara aaye ga (doosre doctor ka naam, wait aur ek click se chunna).
3. **Reception:** ek walk-in par **Start triage** (ya queue me **Triage**): oxygen 82, BP 78/50, heart rate 135, "Shortness of breath" tick, **Run triage**.
   Priority **Critical** aaye gi (wajoohat ke saath), aur wo queue me sab se upar aa jaye ga. **Patient ka number live peeche chala jaye ga.**
4. **Doctor:** waiting list me priority ke badges nazar aayenge. **Call next patient**: Critical wala pehle aaye ga. **Complete consultation** karein.
5. **Doctor:** kisi patient par **Triage**, phir **Change priority** (wajah likh kar). Ye audit log me save hota hai.
6. **Reception:** neeche **Beds** me Critical patient ko khali bed dein (**Assign bed**).
7. **Admin** (`admin@hospital.com`): **Overview** me aaj ke numbers, charts aur AI par nigrani; **Rooms & Beds** me bed bhara hua (**Occupied**) live nazar aaye ga (aur wahin se **Release** bhi kar sakte hain); **Doctors** me naya doctor banayein, room dein, aur **Edit schedule** se uski timing set karein (timing ke baghair patient us ko book nahi kar sakta); **Users** me naya reception account.
8. Patient ki screen par sab kuch bina refresh ke badalta rehta hai.

## Tests

    cd backend
    venv\Scripts\activate
    pip install -r requirements-dev.txt
    python -m pytest -q          (ya run_tests.bat)

77 tests (login/roles, hospital scope, notifications, feedback, booking rules, queue, triage, beds/rooms, doctor management, analytics, WebSocket, AI fallback, simulation). Do tests AI models ke baghair skip ho jate hain.
Ye asli database ko haath nahi lagate (apna khali SQLite use karte hain). PostgreSQL par chalane ke liye alag database `smart_hospital_test` banayein
aur `TEST_DATABASE_URL` set karein. Asli `smart_hospital` par ye tests chalne se inkar kar dete hain, taake data na mite.

## Masail aur hal

| Masla | Hal |
|---|---|
| `python` / `npm` is not recognized | Python/Node install nahi ya PATH me nahi. VS Code band karke dobara kholein, phir bhi na chale to dobara install |
| `password authentication failed` | `backend\.env` me password galat hai |
| `database "smart_hospital" does not exist` | pgAdmin me database banayein (Step 1) |
| Website par "Cannot connect to the server" | Backend nahi chal raha: `run_backend.bat` |
| Doctors list khali | `init_database.bat` (ya `python seed_demo.py`) chalayein |
| Booking par "The doctor is not available on that day" / "The doctor's hours for today are over" | `python seed_demo.py` dobara chalayein (har din ki schedule add karta hai). Demo timing 8 baje se raat 11 baje hai |
| Live page par "Live connection lost" (narangi dot) | Backend band hai, ya `pip install -r requirements.txt` dobara chalayein (WebSocket library `uvicorn[standard]` me hai) |
| Live page par "AI estimate" nahi aata | `train_models.bat` chalayein, phir backend restart |
| Port 5173 is already in use | Purana frontend terminal band karein (Ctrl + C), phir dobara chalayein |
| Ek browser me doosra login pehle ko nikal deta hai | Incognito ya alag browser use karein |

## Ahem baatein (viva ke liye)

- **Dono AI models synthetic data par hain**, asli patients par nahi. Triage model **clinically validate nahi hua**; ye sirf **decision support** hai, final faisla doctor/nurse ka.
- AI wait-time formula se sirf **lagbhag 11% behtar** hai (MAE 5.83 vs 6.55 minute), is liye range bhi di jati hai. Tafseel: `ml/README.md`.
- Triage me Critical ki **recall 86%** hai, magar Critical ke alarm me se aadhe High patients ke hote hain (precision 47%). Ye jaan boojh kar safety ke liye hai.
- **Simulation ka natija:** naye system me sab ka average intezar 36% kam aur Critical ka 73% kam (13.0 se 3.5 minute), lekin sirf priority queue average intezar kam nahi karti aur Low patient ka intezar barhata hai. Ye simulated hai aur uski assumptions `ml/README.md` me hain.
- Admin dashboard ke numbers: "walk-in ka intezar" sirf walk-in patients ka hai (online token ka aane ka waqt maloom nahi hota). "Masroofiyat" = consultation me lagaya waqt / ab tak ki schedule ka waqt.
- Live updates abhi ek server process me hain (zyada servers ke liye Redis chahiye). Ye "Future Work" hai.
- Zyada notes: `docs/VIVA_NOTES.md`. Design: `docs/ARCHITECTURE.md`. API list: `docs/API.md`.

## Multiple hospitals (Stage 12)

Ek platform par kai hospitals chal sakte hain. Har hospital ke apne doctors, rooms, beds aur staff hain. Patients ek hi website par sab hospitals ke doctors dekh sakte hain (hospital dropdown se filter karke).

| Role | Kya kar sakta hai |
|---|---|
| **Platform admin** (`super_admin`) | Naya hospital banana, uska admin banana, hospital band/chalu karna. Overview me sab hospitals ka hisaab |
| **Hospital admin** (`admin`) | Sirf apne hospital ke doctors, rooms/beds, staff, tokens aur dashboard |
| **Reception / Doctor** | Sirf apne hospital ki queue, tokens aur beds |
| **Patient** | Kisi bhi active hospital se token book karna |

Band hospital me booking nahi hoti, aur uske doctors public list me nahi aate.

Demo accounts (`seed_demo.py` banata hai): platform admin `platform@hospital.com` / `platform123`; Demo Hospital Daska: `admin@hospital.com` / `admin123`, `reception@hospital.com` / `reception123`; Demo Clinic Daska: `admin@clinic.com` / `admin123`, `reception@clinic.com` / `reception123`.

**Purana database:** `create_tables.py` ya server shuru hone par `app/migrate.py` purane database me nayi columns (`hospital_id`) jorta hai aur purane data ko ek default hospital se jorta hai. Data nahi mitta.

## Notifications, feedback, profile aur report (Stage 13)

| Feature | Kahan | Kaise kaam karta hai |
|---|---|---|
| **Website notifications** | Navbar me **Notifications** button (count ke saath) | Token book hone par, bulaye jane se pehle ("turn is approaching"), bulaye jane par ("your turn"), doctor ka delay/emergency notice, aur staff ko late-arrival. Har 10 second me taaza hota hai aur WebSocket par foran |
| **Turn approaching** | Patient ka live page | Position 2 par "Your turn is approaching" aur position 1 par "You are next" |
| **Late arrival** | Patient ke live page par **Running late?** | Patient 5 se 30 minute bata sakta hai. Hospital staff ko notification jati hai |
| **Doctor delay / emergency** | Doctor panel me **Notice to patients** | Queue ke sab patients aur hospital staff ko notification, aur patient ke live page par notice |
| **Feedback** | Patient ke **My Tokens** par completed token par **Rate visit** | Ek visit par ek hi feedback. Admin dashboard par average rating aur taaza comments |
| **Patient profile** | Navbar me **Profile** | Naam, umar, gender, phone badalna (email login ke liye fixed) |
| **Doctor specialization** | Admin ke Doctors tab me naya doctor banate waqt | Doctors ki list me dikhti hai |
| **CSV report** | Admin dashboard par **Download CSV** | Apne hospital ke tokens (tareekh, doctor, patient, source, status, waqt) |

### Email aur SMS ki haqiqat (report me zaroor likhein)

* **Website notifications: mukammal.** Database me save hoti hain aur app me dikhti hain.
* **Email:** `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` (aur `.env` me `SMTP_FROM`) di jayein to asal email jata hai. Bina SMTP ke message `outbox.log` me likha jata hai. Asal SMTP server par abhi test nahi hua.
* **SMS: abhi asal SMS nahi jata.** SMS gateway (jaise Twilio) ke liye account aur paise chahiye. Har SMS `outbox.log` me likha jata hai, taake dikhe ke kya bhejna tha. Gateway ko `app/services/notifications.py` ke `send_sms` me jora ja sakta hai.

Ye features ek server process par chalte hain (WebSocket aur notifications dono). Zyada servers ke liye Redis aur SMS gateway Future Work hain.


## Admin: Tokens & Patients (Stage 14)

Admin dashboard me **Tokens & Patients** tab: kisi bhi din ke tokens (date chun sakte hain), waiting token cancel karna, aur apne hospital ke patients ki list (visits ke saath).

**Known limitation (report me likhein):** walk-in patient ka account nahi hota, is liye har walk-in token naya patient record banata hai. Ek hi insaan do baar walk-in aaye to do alag records bante hain. Online patients (jinka login hai) ek hi record rakhte hain. Ye sirf walk-in ke liye hai, aur asli system me national ID ya phone se milana behtar hoga.


## Email, SMS aur response time (Stage 15)

- **Email:** `backend/.env` me `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` bharein to asal email jata hai (Gmail app password ke saath). Khali chhor dein to email `outbox.log` me likha jata hai.
- **SMS:** `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM` bharein to Twilio se asal SMS jata hai. Khali chhor dein to SMS `outbox.log` me likha jata hai.
- Dono ke liye example lines `backend/.env.example` me hain (comment me).
- Dono paths tests me local servers par check hote hain. Asli Gmail ya Twilio account par abhi test nahi hua.

**Response time:** `backend` folder me venv active karke `python benchmark_api.py` chalayein. Results `docs\PERFORMANCE.md` me save hote hain.


## Daska ke hospitals (demo ke liye)

Proposal ke mutabiq demo "selected hospitals in Daska" par hona hai. `backend/data/daska_hospitals.json` me wo hospitals hain jo online sources me mile. **Ye poori list nahi hai.** Sources ek dusre se mail nahi khate (addresses aur phone numbers), is liye har entry ke saath sources aur conflicts likhe hain.

Pehle har entry ko confirm karein (sarkari list, Google Maps, aur hospital se baat ya visit). Jo confirm na ho, usay `"include": false` kar dein.

Import chalane ke liye (backend folder me, venv active):

    python import_hospitals.py

Har hospital ko ek room, teen beds, ek admin, ek reception aur ek **Demo Doctor** milta hai. Ye asli doctors nahi hain. Demo logins ka format script ke output me hai. Real hospital ke naam demo me use karne se pehle supervisor se permission lein.
