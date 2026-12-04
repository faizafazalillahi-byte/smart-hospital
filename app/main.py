from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import models  # noqa: F401  (tables register hone ke liye)
from .database import Base, engine
from .routers import auth, admin, departments, doctors, appointments, queue, triage, ws

@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Nayi tables (jaise triage_audit) server shuru hote hi khud ban jati hain. Maujooda tables ko chhuta nahi.
    Base.metadata.create_all(bind=engine)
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
app.include_router(admin.router)
app.include_router(departments.router)
app.include_router(doctors.router)
app.include_router(appointments.router)
app.include_router(queue.router)
app.include_router(triage.router)
app.include_router(ws.router)


@app.get("/")
def home():
    return {"message": "Smart Hospital API chal rahi hai"}
