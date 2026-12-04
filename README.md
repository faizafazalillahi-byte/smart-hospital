# Smart Hospital

Smart Hospital is a hospital queue and appointment app. The frontend uses React and Vite. The backend uses FastAPI and PostgreSQL.

## Project folders

- `frontend/` — React app, Vite settings, and JavaScript dependencies
- `backend/` — FastAPI app, tests, Python dependencies, database helpers, AI models, and project documentation
- `backend/ml/` — datasets, model training scripts, reports, and saved models

## Windows setup

1. Install Python 3.11 or 3.12, Node.js 20.19+ or 22.12+, and PostgreSQL.
2. Run `setup.bat` from the project folder.
3. Open `backend/.env` and enter your PostgreSQL password.
4. Create the `smart_hospital` database in PostgreSQL, then run `init_database.bat`.
5. Run `run_backend.bat` and `run_frontend.bat` in separate windows.
6. Open `http://localhost:5173`. The API documentation is at `http://127.0.0.1:8000/docs`.

The launch scripts are in the project folder. They start the matching files from `backend/` or `frontend/`.

## Run each part manually

Frontend:

```text
cd frontend
npm install
npm run dev
```

Backend dependencies are listed in `backend/requirements.txt`. Run the backend from its folder so Python can find the `app` package:

```text
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python make_env.py
uvicorn app.main:app --reload
```

Set up `backend/.env` before starting the backend. Copy `backend/.env.example` if you need a template. Keep `.env` private and never upload it.

## Tests and AI models

- Run `run_tests.bat` to run the backend tests.
- Run `train_models.bat` to rebuild the AI models in `backend/ml/`.

The AI examples use synthetic data. The triage model is not clinically validated and is only a support tool; a healthcare professional makes the final decision.
