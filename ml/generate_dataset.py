"""
Synthetic OPD queue dataset generator.

We simulate a real OPD:
  * Patients arrive over time (the busiest period is 10 to 12 in the morning, and Monday is the busiest day)
  * Each doctor sees one patient at a time (FCFS)
  * Consultation time depends on the department, the patient's age, whether the patient is new or old, and the doctor's speed

Then the state of the queue at each moment (snapshot) and "how long after that the patient was called" are recorded.
This is our training data.

IMPORTANT: this is SYNTHETIC data (not real hospital data). State this clearly in the report.
With real data, fill in the same columns and train the model again.

How to run:   python generate_dataset.py
"""
import argparse
import bisect
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------- Simulation settings (list these as "assumptions" in the report) ----------------
# mean = average consultation minutes, sd_log = variation in consultation time, demand = patient demand
DEPARTMENTS = {
    "General Medicine": dict(mean=9, sd_log=0.45, demand=1.00),
    "Cardiology":       dict(mean=14, sd_log=0.40, demand=0.70),
    "Pediatrics":       dict(mean=11, sd_log=0.40, demand=0.90),
    "Orthopedics":      dict(mean=12, sd_log=0.50, demand=0.65),
    "Dermatology":      dict(mean=7, sd_log=0.40, demand=0.80),
    "ENT":              dict(mean=8, sd_log=0.45, demand=0.75),
}
DOCTORS_PER_DEPT = 2

HOURLY_RATE = {9: 0.9, 10: 1.4, 11: 1.5, 12: 1.1, 13: 0.7}   # rush by hour
DAY_FACTOR = {0: 1.30, 1: 1.10, 2: 1.00, 3: 1.00, 4: 0.90, 5: 0.80}  # 0=Monday ... 5=Saturday
BASE_RATE = 3.2            # patients per hour per doctor (before the rush factor)
SESSION_START = 9 * 60     # 09:00 (minutes me)
ARRIVAL_END = 13 * 60 + 30  # new patients arrive until 13:30
ELDERLY_AGE = 60


def make_doctors(rng):
    doctors = []
    doctor_id = 1
    for dept, cfg in DEPARTMENTS.items():
        for _ in range(DOCTORS_PER_DEPT):
            speed = float(np.clip(rng.normal(1.0, 0.10), 0.8, 1.25))   # how fast or slow the doctor really is
            # The configured "average consult time" in the hospital differs slightly from the real one
            configured = max(4, int(round(cfg["mean"] * speed * rng.uniform(0.85, 1.15))))
            doctors.append(dict(doctor_id=doctor_id, department=dept, speed=speed, configured_avg=configured))
            doctor_id += 1
    return doctors


def simulate_day(rng, day, doctor):
    """Simulates one day for one doctor and returns the snapshot rows."""
    cfg = DEPARTMENTS[doctor["department"]]
    dow = day.weekday()
    day_multiplier = DAY_FACTOR[dow] * rng.lognormal(0, 0.20)   # some days are suddenly busier

    # 1) Patient arrival times (non-uniform Poisson)
    arrivals = []
    for hour, rel in HOURLY_RATE.items():
        start = hour * 60
        end = min((hour + 1) * 60, ARRIVAL_END)
        expected = BASE_RATE * cfg["demand"] * rel * day_multiplier * (end - start) / 60
        n = rng.poisson(expected)
        arrivals.extend(rng.uniform(start, end, n))
    arrivals = np.sort(np.array(arrivals))
    n = len(arrivals)
    if n == 0:
        return []

    # 2) Patient characteristics
    if doctor["department"] == "Pediatrics":
        ages = rng.integers(0, 15, n)
    else:
        ages = np.clip(rng.normal(42, 18, n), 15, 90).astype(int)
    elderly = (ages >= ELDERLY_AGE).astype(int)
    is_new = rng.random(n) < 0.4

    # 3) Queue chalana (FCFS, ek doctor)
    starts, ends, durations = [], [], []
    free_at = float(SESSION_START)
    for i in range(n):
        start = max(arrivals[i], free_at)
        progress = float(np.clip((start - SESSION_START) / 300, 0, 1.6))
        mean_eff = (cfg["mean"] * doctor["speed"]
                    * (1.25 if elderly[i] else 1.0)
                    * (1.30 if is_new[i] else 0.85)
                    * (1 + 0.08 * progress))                       # din dhalte thakawat
        sigma = cfg["sd_log"]
        duration = float(np.clip(mean_eff * rng.lognormal(-sigma ** 2 / 2, sigma), 2, 60))
        end = start + duration
        starts.append(start)
        ends.append(end)
        durations.append(duration)
        free_at = end + rng.uniform(0.3, 1.5)   # time taken to call the next patient
    elderly_prefix = np.concatenate([[0], np.cumsum(elderly)])  # to count quickly

    # 4) Snapshots: when a patient arrives, and each time the queue moves forward
    rows = []
    for i in range(n):
        times = [arrivals[i]] + [s for s in starts[:i] if arrivals[i] < s < starts[i]]
        for t in times:
            first_waiting = bisect.bisect_right(starts, t)     # first patient who has not been called yet
            first_waiting = min(first_waiting, i)
            patients_ahead = i - first_waiting
            elderly_ahead = int(elderly_prefix[i] - elderly_prefix[first_waiting])

            serving, serving_elapsed = 0, 0.0
            if first_waiting > 0:
                j = first_waiting - 1
                if starts[j] <= t < ends[j]:
                    serving, serving_elapsed = 1, t - starts[j]

            completed = bisect.bisect_right(ends, t)
            if completed > 0:
                recent = durations[max(0, completed - 5):completed]
                recent_pace = float(np.mean(recent))        # real average of the last 5 patients
            else:
                recent_pace = float(doctor["configured_avg"])

            rows.append((
                day.isoformat(), doctor["doctor_id"], doctor["department"], i + 1,
                patients_ahead, serving, round(serving_elapsed, 2), elderly_ahead,
                doctor["configured_avg"], round(recent_pace, 2), completed,
                round(t / 60, 3), dow,
                round(starts[i] - t, 2),
            ))
    return rows


COLUMNS = [
    "date", "doctor_id", "department", "patient_no",
    "patients_ahead", "serving", "serving_elapsed", "elderly_ahead",
    "doctor_avg_consult", "recent_pace", "completed_today",
    "hour_of_day", "day_of_week",
    "wait_minutes",   # TARGET: minutes from this moment until the patient is called
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=240, help="number of working days to simulate")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default=str(Path(__file__).parent / "data" / "queue_snapshots.csv"))
    args = parser.parse_args()

    rng = np.random.default_rng(args.seed)
    doctors = make_doctors(rng)

    rows, patients, day, simulated = [], 0, date(2026, 1, 5), 0   # 5 Jan 2026 = Monday
    while simulated < args.days:
        if day.weekday() != 6:            # Sunday band
            for doctor in doctors:
                day_rows = simulate_day(rng, day, doctor)
                rows.extend(day_rows)
                patients += len({r[3] for r in day_rows})
            simulated += 1
        day += timedelta(days=1)

    df = pd.DataFrame(rows, columns=COLUMNS)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)

    print(f"Dataset ban gaya: {args.out}")
    print(f"  Doctors: {len(doctors)}, Din: {args.days}")
    print(f"  Rows (snapshots): {len(df):,}")
    # Each patient's wait, from arrival in the queue (their first snapshot)
    first = df.drop_duplicates(["date", "doctor_id", "patient_no"])
    print(f"  Patients: {len(first):,}")
    print(f"  Patient wait (on arrival): mean={first.wait_minutes.mean():.1f} min, "
          f"median={first.wait_minutes.median():.1f} min, over 30 min={100*(first.wait_minutes>30).mean():.1f}%, "
          f"max={first.wait_minutes.max():.0f} min")


if __name__ == "__main__":
    main()
