"""
Queue simulation: old way (FCFS) vs new system (AI triage + priority queue + doctor suggestion).

The same patient stream (same arrivals, same age, vitals and symptoms, same random consultation times) is used for several
"policies", so the difference comes only from the policy (common random numbers):

  A. FCFS + patient picks the doctor (random)               <- old way
  B. FCFS + reception suggests the doctor with the shortest wait
  C. Priority queue + true (correct) triage + random doctor <- "if triage were perfect" (upper limit)
  D. Priority queue + AI triage (model + safety rules) + random doctor
  E. Priority queue + AI triage + doctor suggestion           <- full new system

The priority queue rule is the same as in the real system (backend/app/services/queue.py):
Critical, then High (by token order), then Medium/Low by a score (aging, so Low patients do not wait forever).

IMPORTANT: this is a SIMULATION, not a real hospital. The results depend on the assumptions listed below
(list them under "Assumptions" and "Limitations" in the report). Like the dataset, this only shows the method.

How to run:   python simulate_queue.py            (the triage model should be trained first; otherwise triage uses only the rules)
"""
import argparse
import json
import sys
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "backend"))
sys.path.insert(0, str(HERE))

import generate_dataset as W            # noqa: E402  (doctors, departments, arrival ka pattern)
import generate_triage_dataset as T     # noqa: E402  (patient: umar, vitals, alamaat, priority)
from app.services.triage_rules import PRIORITY_LABELS, SYMPTOMS, VITAL_KEYS, rule_floor  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

MODEL_PATH = HERE / "trained_models" / "triage_model.joblib"
REPORT_DIR = HERE / "reports"
AGING_TOKENS = 10                      # matches backend/app/services/queue.py
LABELS = ["Critical", "High", "Medium", "Low"]

# Consultation time depends on priority (Critical patients take longer). This is an assumption.
PRIORITY_TIME_FACTOR = {1: 1.40, 2: 1.15, 3: 1.00, 4: 0.80}

POLICIES = {
    "A. FCFS + random doctor (old way)":       dict(discipline="fcfs", triage="none", assign="random"),
    "B. FCFS + doctor suggestion":           dict(discipline="fcfs", triage="none", assign="suggest"),
    "C. Priority + correct triage":              dict(discipline="priority", triage="oracle", assign="random"),
    "D. Priority + AI triage":                dict(discipline="priority", triage="ai", assign="random"),
    "E. Priority + AI triage + suggestion (new system)": dict(discipline="priority", triage="ai", assign="suggest"),
}


# ------------------------------------------------------------------ generate patients
def make_days(n_days, seed):
    """Patients for each day (arrival time, department, age, vitals, symptoms, true priority, random numbers)."""
    rng = np.random.default_rng(seed)
    doctors = W.make_doctors(rng)
    depts = list(W.DEPARTMENTS)
    days, day = [], W.date(2026, 1, 5)
    while len(days) < n_days:
        if day.weekday() != 6:
            day_patients = []
            for dept in depts:
                cfg = W.DEPARTMENTS[dept]
                mult = W.DAY_FACTOR[day.weekday()] * rng.lognormal(0, 0.20)
                for hour, rel in W.HOURLY_RATE.items():
                    start, end = hour * 60, min((hour + 1) * 60, W.ARRIVAL_END)
                    expected = W.BASE_RATE * cfg["demand"] * rel * mult * W.DOCTORS_PER_DEPT * (end - start) / 60
                    for t in rng.uniform(start, end, rng.poisson(expected)):
                        p = T.make_patient(rng)
                        p.update(arrival=float(t), dept=dept, u=float(rng.random()),
                                 z=float(rng.lognormal(-0.5 * 0.45 ** 2, 0.45)),
                                 overhead=float(rng.uniform(0.3, 1.5)))
                        day_patients.append(p)
            day_patients.sort(key=lambda p: p["arrival"])
            days.append(day_patients)
        day += W.timedelta(days=1)
    return doctors, days


def ai_priorities(patients, use_model=True):
    """AI triage: model (cost-sensitive) + safety rules. If there is no model, only the rules are used (if no rule applies, Medium)."""
    floors = np.array([rule_floor(p["age"], {k: p[k] for k in VITAL_KEYS}, [s for s in SYMPTOMS if p[s]])[0]
                       for p in patients])
    if use_model and MODEL_PATH.exists():
        bundle = joblib.load(MODEL_PATH)
        X = pd.DataFrame(patients)[bundle["features"]]
        expected_cost = bundle["pipeline"].predict_proba(X) @ np.array(bundle["cost_matrix"])
        model_pred = np.array(bundle["classes"])[expected_cost.argmin(axis=1)]
        return np.minimum(model_pred, floors), "model + safety rules"
    return np.where(floors < 4, floors, 3), "safety rules only"


# ------------------------------------------------------------------ simulation
def sort_key(priority, token):
    return (priority, token) if priority <= 2 else (3, priority * AGING_TOKENS + token)


def simulate_day(patients, doctors, policy, priorities):
    """One day, one policy: each patient's wait (minutes). priorities[i] = the priority used in the queue."""
    by_dept = {}
    for d in doctors:
        by_dept.setdefault(d["department"], []).append(d["doctor_id"])
    queue = {d["doctor_id"]: [] for d in doctors}        # (token, patient index)
    busy = {d["doctor_id"]: False for d in doctors}
    token = {d["doctor_id"]: 0 for d in doctors}
    free_at = {d["doctor_id"]: 0.0 for d in doctors}
    info = {d["doctor_id"]: d for d in doctors}
    wait = np.full(len(patients), np.nan)
    served_by = np.zeros(len(patients), dtype=int)
    events = []                                            # (waqt, qism, patient/doctor)

    import heapq
    for i, p in enumerate(patients):
        heapq.heappush(events, (p["arrival"], 1, i))       # kind 1 = arrival, 0 = doctor ready (first)

    def start_next(doc, now):
        waiting = queue[doc]
        if not waiting:
            busy[doc] = False
            return
        if policy["discipline"] == "fcfs":
            pick = min(waiting)
        else:
            pick = min(waiting, key=lambda tw: sort_key(priorities[tw[1]], tw[0]))
        waiting.remove(pick)
        i = pick[1]
        p = patients[i]
        wait[i] = now - p["arrival"]
        served_by[i] = doc
        duration = float(np.clip(W.DEPARTMENTS[p["dept"]]["mean"] * info[doc]["speed"] * PRIORITY_TIME_FACTOR[p["priority"]]
                                 * (1.25 if p["age"] >= 60 else 1.0) * p["z"], 2, 90))
        busy[doc] = True
        heapq.heappush(events, (now + duration + p["overhead"], 0, doc))

    while events:
        now, kind, ref = heapq.heappop(events)
        if kind == 0:
            start_next(ref, now)
            continue
        p = patients[ref]
        docs = by_dept[p["dept"]]
        if policy["assign"] == "random":
            doc = docs[min(int(p["u"] * len(docs)), len(docs) - 1)]
        else:   # shortest wait: (inside + waiting) x the doctor's configured average
            doc = min(docs, key=lambda d: ((len(queue[d]) + (1 if busy[d] else 0)) * info[d]["configured_avg"], d))
        queue[doc].append((token[doc], ref))
        token[doc] += 1
        if not busy[doc]:
            start_next(doc, now)
    return wait, served_by


def summarize(waits, true_pr, served_by, n_doctor_days):
    """Summary of all days for one policy."""
    allw = np.concatenate(waits)
    pr = np.concatenate(true_pr)
    out = {
        "mean_wait": float(allw.mean()), "median_wait": float(np.median(allw)),
        "p90_wait": float(np.percentile(allw, 90)), "max_wait_mean_per_day": float(np.mean([w.max() for w in waits])),
    }
    for k, label in enumerate(LABELS, start=1):
        sel = allw[pr == k]
        out[f"mean_wait_{label}"] = float(sel.mean())
        out[f"p90_wait_{label}"] = float(np.percentile(sel, 90))
    crit = allw[pr == 1]
    out["critical_seen_within_10_min_%"] = float(100 * (crit <= 10).mean())
    out["critical_seen_within_30_min_%"] = float(100 * (crit <= 30).mean())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=200)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--no-model", action="store_true", help="use only safety rules instead of the AI triage")
    ap.add_argument("--out", default=str(REPORT_DIR))
    args = ap.parse_args()

    doctors, days = make_days(args.days, args.seed)
    n_patients = sum(len(d) for d in days)
    all_patients = [p for d in days for p in d]
    ai, ai_name = ai_priorities(all_patients, use_model=not args.no_model)
    ai_by_day, pos = [], 0
    for d in days:
        ai_by_day.append(ai[pos:pos + len(d)]); pos += len(d)
    print(f"{args.days} din, {n_patients:,} patients, {len(doctors)} doctors | AI triage: {ai_name}")

    results, day_means, crit_means = {}, {}, {}
    for name, pol in POLICIES.items():
        waits, true_pr, served = [], [], []
        for d, patients in enumerate(days):
            truth = np.array([p["priority"] for p in patients])
            used = {"none": np.full(len(patients), 3), "oracle": truth, "ai": ai_by_day[d]}[pol["triage"]]
            w, s = simulate_day(patients, doctors, pol, used)
            waits.append(w); true_pr.append(truth); served.append(s)
        results[name] = summarize(waits, true_pr, served, args.days * len(doctors))
        day_means[name] = np.array([w.mean() for w in waits])
        crit_means[name] = np.array([w[t == 1].mean() if (t == 1).any() else np.nan for w, t in zip(waits, true_pr)])
        # is the doctors' workload even?
        loads = [np.bincount(s, minlength=max(d["doctor_id"] for d in doctors) + 1)[1:] for s in served]
        results[name]["doctor_load_std"] = float(np.mean([l.std() for l in loads]))
        results[name]["_waits"] = np.concatenate(waits); results[name]["_true"] = np.concatenate(true_pr)

    # paired difference (against baseline A), day by day
    base = list(POLICIES)[0]
    for name in POLICIES:
        d_all = day_means[name] - day_means[base]
        d_crit = crit_means[name] - crit_means[base]
        d_crit = d_crit[~np.isnan(d_crit)]
        results[name]["diff_mean_wait_vs_A"] = float(d_all.mean())
        results[name]["diff_mean_wait_vs_A_ci95"] = float(1.96 * d_all.std(ddof=1) / np.sqrt(len(d_all)))
        results[name]["diff_critical_wait_vs_A"] = float(d_crit.mean()) if len(d_crit) else None
        results[name]["diff_critical_wait_vs_A_ci95"] = float(1.96 * d_crit.std(ddof=1) / np.sqrt(len(d_crit))) if len(d_crit) > 1 else None

    # ---- table print ----
    cols = ["mean_wait", "p90_wait", "mean_wait_Critical", "mean_wait_High", "mean_wait_Medium", "mean_wait_Low",
            "critical_seen_within_10_min_%"]
    table = pd.DataFrame({n: {c: results[n][c] for c in cols} for n in POLICIES}).T.round(1)
    print("\n=== Average wait (minutes), average of 200 days ===")
    print(table.to_string())
    print("\n=== Difference from policy A (old way), minutes, with 95% confidence ===")
    for n in list(POLICIES)[1:]:
        r = results[n]
        crit = f"{r['diff_critical_wait_vs_A']:+.1f} +/- {r['diff_critical_wait_vs_A_ci95']:.1f}" if r["diff_critical_wait_vs_A"] is not None else "-"
        print(f"  {n:44s} overall average: {r['diff_mean_wait_vs_A']:+.1f} +/- {r['diff_mean_wait_vs_A_ci95']:.1f} | Critical: {crit}")

    # ---- save ----
    out = Path(args.out); out.mkdir(exist_ok=True, parents=True)
    clean = {n: {k: v for k, v in r.items() if not k.startswith("_")} for n, r in results.items()}
    (out / "simulation_results.json").write_text(json.dumps(
        {"days": args.days, "patients": n_patients, "ai_triage": ai_name, "seed": args.seed, "policies": clean}, indent=2))
    table.to_csv(out / "simulation_table.csv")

    colors = ["#94a3b8", "#60a5fa", "#fbbf24", "#a78bfa", "#0d9488"]
    short = [n.split(".")[0] for n in POLICIES]
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.6))
    x = np.arange(4); w = 0.16
    for k, n in enumerate(POLICIES):
        axes[0].bar(x + (k - 2) * w, [results[n][f"mean_wait_{l}"] for l in LABELS], w, color=colors[k], label=n)
    axes[0].set_xticks(x); axes[0].set_xticklabels(LABELS); axes[0].set_ylabel("Average wait (minutes)")
    axes[0].set_title("Average wait by true priority"); axes[0].legend(fontsize=7)
    for k, n in enumerate(POLICIES):
        cw = np.sort(results[n]["_waits"][results[n]["_true"] == 1])
        axes[1].plot(cw, np.arange(1, len(cw) + 1) / len(cw) * 100, color=colors[k], label=short[k], linewidth=2)
    axes[1].set_xlim(0, 90); axes[1].set_xlabel("Critical patient wait (minutes)"); axes[1].set_ylabel("% of Critical patients seen by this time")
    axes[1].set_title("Critical patients: how quickly they are seen"); axes[1].legend(fontsize=8, loc="lower right"); axes[1].grid(alpha=.3)
    fig.tight_layout(); fig.savefig(out / "simulation_wait_by_priority.png", dpi=130); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 4))
    ax.bar(short, [results[n]["mean_wait"] for n in POLICIES], color=colors, label="Mean of all patients")
    ax.plot(short, [results[n]["p90_wait"] for n in POLICIES], "ko--", label="90% of patients wait less than this")
    ax.set_ylabel("Minutes"); ax.set_title("Overall wait of all patients"); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(out / "simulation_overall_wait.png", dpi=130); plt.close(fig)
    print(f"\nReports: {out}")


if __name__ == "__main__":
    main()
