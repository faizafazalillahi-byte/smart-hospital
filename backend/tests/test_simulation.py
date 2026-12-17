"""Queue simulation (ml/simulate_queue.py) ke tests: ye yaqeeni banate hain ke simulation sahi chal raha hai
aur wahi queue ka usool istemal karta hai jo asli system karta hai."""
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("matplotlib")
pytest.importorskip("pandas")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ml"))
import simulate_queue as sim  # noqa: E402

from app.services.queue import sort_key as app_sort_key  # noqa: E402

DOCTOR = [dict(doctor_id=1, department="General Medicine", speed=1.0, configured_avg=10)]


def patient(arrival, priority, age=30):
    return dict(arrival=arrival, dept="General Medicine", priority=priority, age=age, z=1.0, overhead=0.5, u=0.0)


def start_order(patients, policy):
    """Patients ki wo tarteeb jis me unhein doctor ke paas bulaya gaya."""
    wait, _ = sim.simulate_day(patients, DOCTOR, sim.POLICIES[policy], np.array([p["priority"] for p in patients]))
    starts = [p["arrival"] + w for p, w in zip(patients, wait)]
    return list(np.argsort(starts))


def test_fcfs_serves_in_arrival_order():
    patients = [patient(0, 3), patient(1, 4), patient(2, 1), patient(3, 3)]
    assert start_order(patients, "A. FCFS + random doctor (old way)") == [0, 1, 2, 3]


def test_priority_queue_order_matches_the_app_rules():
    # Doctor pehle patient me masroof; baqi teen line me lagte hain
    patients = [patient(0, 3), patient(1, 4), patient(2, 1), patient(3, 3)]
    # Critical pehle, phir Medium (token 3 -> score 33), phir Low (token 1 -> score 41): aging ki wajah se Low bhooka nahi marta
    assert start_order(patients, "D. Priority + AI triage") == [0, 2, 3, 1]


def test_sort_key_is_identical_to_the_app():
    class T:
        def __init__(self, priority, token_no):
            self.priority, self.token_no = priority, token_no
    for a in range(1, 5):
        for b in range(1, 5):
            for ta in (0, 1, 7, 12, 40):
                for tb in (0, 1, 7, 12, 40):
                    mine = sim.sort_key(a, ta) < sim.sort_key(b, tb)
                    app = app_sort_key(T(a, ta)) < app_sort_key(T(b, tb))
                    assert mine == app, (a, ta, b, tb)


@pytest.fixture(scope="module")
def small_world():
    doctors, days = sim.make_days(12, seed=7)
    return doctors, days


def run_policy(world, name):
    doctors, days = world
    policy = sim.POLICIES[name]
    waits, truth = [], []
    for patients in days:
        t = np.array([p["priority"] for p in patients])
        ai, _ = sim.ai_priorities(patients, use_model=False)          # sirf rules: test ko trained model ki zaroorat nahi
        used = {"none": np.full(len(patients), 3), "oracle": t, "ai": ai}[policy["triage"]]
        w, _ = sim.simulate_day(patients, doctors, policy, used)
        waits.append(w); truth.append(t)
    return np.concatenate(waits), np.concatenate(truth)


def test_every_patient_is_served_once_and_waits_are_valid(small_world):
    for name in sim.POLICIES:
        waits, _ = run_policy(small_world, name)
        assert not np.isnan(waits).any() and (waits >= 0).all(), name


def test_same_seed_gives_same_result(small_world):
    a, _ = run_policy(small_world, list(sim.POLICIES)[0])
    doctors, days = sim.make_days(12, seed=7)
    b, _ = run_policy((doctors, days), list(sim.POLICIES)[0])
    assert np.array_equal(a, b)


def test_priority_helps_critical_and_suggestion_helps_everyone(small_world):
    names = list(sim.POLICIES)
    base, truth = run_policy(small_world, names[0])
    oracle, _ = run_policy(small_world, names[2])
    suggest, _ = run_policy(small_world, names[1])
    assert oracle[truth == 1].mean() < base[truth == 1].mean() * 0.8        # Critical ka intezar kaafi kam
    assert oracle[truth == 4].mean() > base[truth == 4].mean()              # qeemat: Low patient ka intezar zyada
    assert suggest.mean() < base.mean()                                     # doctor ka mashwara sab ka intezar kam karta hai
