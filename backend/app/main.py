from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import models  # noqa: F401  (tables register hone ke liye)
from .database import engine
from .migrate import ensure_schema
from .routers import (admin, analytics, appointments, auth, departments, doctors, feedback, hospitals, notifications,
                      patients, queue, resources, triage, ws)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Nayi tables aur nayi columns server shuru hote hi khud ban jati hain, purana data salamat rehta hai.
    ensure_schema(engine)
    yield


app = FastAPI(title="Smart Hospital Queue System", lifespan=lifespan)

# React frontend (Vite) ko backend se baat karne ki ijazat
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(hospitals.router)
app.include_router(notifications.router)
app.include_router(feedback.router)
app.include_router(patients.router)
app.include_router(admin.router)
app.include_router(departments.router)
app.include_router(doctors.router)
app.include_router(appointments.router)
app.include_router(queue.router)
app.include_router(triage.router)
app.include_router(resources.router)
app.include_router(analytics.router)
app.include_router(ws.router)


@app.get("/")
def home():
    return {"message": "Smart Hospital API is running"}
