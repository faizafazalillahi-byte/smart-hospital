"""Response time benchmark. Runs common API calls several times and reports the median and 95th percentile (ms).

It runs the app on this computer without a network (FastAPI TestClient) and uses a temporary database.
So the numbers are lower than real browser load times. They show only the server code time.

How to run (in the backend folder, venv active):   python benchmark_api.py
No demo data is needed first: the script creates its own temporary database.
"""
import os
import platform
import runpy
import statistics
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
TMP = tempfile.mkdtemp(prefix="bench_")
os.environ["DATABASE_URL"] = f"sqlite:///{TMP}/bench.db"
os.environ["SECRET_KEY"] = "benchmark-secret-key-long-enough-123456"
os.environ["OUTBOX_PATH"] = f"{TMP}/outbox.log"
sys.path.insert(0, str(HERE))
os.chdir(HERE)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

PATIENTS = 30          # the demo doctor's daily capacity is 30; more bookings correctly return an error
CALLS = 25
rows = []


def login(c, email, pw="doctor123"):
    r = c.post("/auth/login", data={"username": email, "password": pw})
    assert r.status_code == 200, (email, r.text)
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def timed(label, fn, n):
    samples, bad = [], 0
    for _ in range(n):
        t = time.perf_counter()
        r = fn()
        samples.append((time.perf_counter() - t) * 1000)
        if r.status_code >= 400:
            bad += 1
    samples.sort()
    rows.append((label, statistics.median(samples), samples[int(0.95 * (len(samples) - 1))], n, bad))


if __name__ == "__main__":
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):
        runpy.run_path(str(HERE / "seed_demo.py"), run_name="__main__")

    with TestClient(app) as c:
        staff = {k: login(c, e, p) for k, (e, p) in {
            "reception": ("reception@hospital.com", "reception123"),
            "admin": ("admin@hospital.com", "admin123"),
            "doctor": ("ahmed@hospital.com", "doctor123")}.items()}
        doctor_id = c.get("/doctors", params={"hospital_id": 1}).json()[0]["id"]
        tomorrow = str(date.today() + timedelta(days=1))

        # register patients (bcrypt time is not measured here)
        patients = []
        for i in range(PATIENTS):
            email = f"bench{i}@test.com"
            c.post("/auth/register", json={"name": f"Bench {i}", "email": email, "password": "pass1234",
                                           "age": 30, "gender": "male", "phone": "03001234567"})
            patients.append(login(c, email, "pass1234"))

        # walk-ins in today's queue
        for i in range(CALLS + 5):
            c.post("/appointments/walkin", headers=staff["reception"], json={
                "name": f"Walk {i}", "age": 40, "gender": "male", "phone": "03111111111", "doctor_id": doctor_id})

        timed("POST /auth/login (bcrypt)", lambda: c.post("/auth/login", data={"username": "ahmed@hospital.com", "password": "doctor123"}), 10)
        timed("GET /doctors (public list)", lambda: c.get("/doctors"), 50)
        timed("GET /doctors/{id}/slots", lambda: c.get(f"/doctors/{doctor_id}/slots", params={"date": tomorrow}), 50)
        timed("GET /queue/doctor/{id} (public summary)", lambda: c.get(f"/queue/doctor/{doctor_id}"), 50)
        it = iter(patients)
        timed("POST /appointments (online token)",
              lambda: c.post("/appointments", headers=next(it), json={"doctor_id": doctor_id, "appointment_date": tomorrow}),
              PATIENTS)
        timed("GET /queue/my-status (patient)", lambda: c.get("/queue/my-status", headers=patients[0]), 50)
        timed("GET /queue/today (doctor)", lambda: c.get("/queue/today", headers=staff["doctor"]), 50)
        timed("GET /analytics/overview (admin, 7 days)", lambda: c.get("/analytics/overview", headers=staff["admin"]), 20)

        # call-next: call one patient each time, then complete (complete time is not measured)
        samples, bad = [], 0
        for _ in range(CALLS):
            t = time.perf_counter()
            r = c.post("/queue/call-next", headers=staff["doctor"])
            samples.append((time.perf_counter() - t) * 1000)
            if r.status_code >= 400:
                bad += 1
                break
            c.post(f"/queue/{r.json()['id']}/complete", headers=staff["doctor"])
        samples.sort()
        rows.append(("POST /queue/call-next (doctor)", statistics.median(samples),
                     samples[int(0.95 * (len(samples) - 1))], len(samples), bad))

    print(f"Machine: {platform.processor() or platform.machine()}, {os.cpu_count()} CPU(s), Python {platform.python_version()}")
    print(f"{'Operation':44s} {'median ms':>10s} {'p95 ms':>9s} {'runs':>6s} {'errors':>7s}")
    for label, med, p95, n, bad in rows:
        print(f"{label:44s} {med:10.1f} {p95:9.1f} {n:6d} {bad:7d}")
    out = HERE.parent / "docs" / "PERFORMANCE.md"
    out.parent.mkdir(exist_ok=True)
    lines = ["# Response time (measured)", "",
             f"Measured with `backend/benchmark_api.py` on: {platform.processor() or platform.machine()}, "
             f"{os.cpu_count()} CPU(s), Python {platform.python_version()}.", "",
             "Method: the app runs in one process (FastAPI TestClient, no network) on a temporary SQLite database "
             "with the demo data. Each row is repeated several times. Median and 95th percentile are in milliseconds. "
             "Real times in a browser on a hospital network will be higher (network and rendering add to them).", "",
             "| Operation | median ms | p95 ms | runs | errors |", "|---|---|---|---|---|"]
    lines += [f"| {l} | {m:.1f} | {p:.1f} | {n} | {b} |" for l, m, p, n, b in rows]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nSaved: {out}")
