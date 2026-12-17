# AI Models (ml folder)

This folder holds the **two AI models** and the **queue simulation** of the project:

| Model | What it does | Where it is used |
|---|---|---|
| **1. Wait-time prediction** | How many minutes a patient will probably wait (estimate + range) | Live queue page, doctor and reception panels |
| **2. Triage (urgency)** | How urgent a patient is: Critical / High / Medium / Low | Triage form, and the order of the queue |

> **Both models are trained on SYNTHETIC (generated) data, not on real patients.** State this clearly in the report and in the viva.
> The triage model has **not** been clinically validated. It is **decision support only**; the final decision is always made by the doctor or nurse.

## How to run

From the project's main folder (with the backend `venv` active):

    pip install -r ml/requirements.txt

    python ml/generate_dataset.py            # wait-time dataset (about 2 seconds)
    python ml/train_wait_model.py            # wait-time model (20 to 30 seconds)

    python ml/generate_triage_dataset.py     # triage dataset (about 2 seconds)
    python ml/train_triage_model.py          # triage model (30 to 40 seconds)
    python ml/simulate_queue.py              # old way (FCFS) vs new system simulation (20 to 30 seconds)

On Windows, run all of these with one command: `train_models.bat` (in the main folder). Then restart the backend.
If a model file is missing, the system **does not stop**: the wait time uses the old formula, and triage uses only the safety rules.

## Files

| File | Purpose |
|---|---|
| `generate_dataset.py` | Simulates an OPD queue and creates the wait-time dataset |
| `train_wait_model.py` | Trains and compares the wait-time models; writes `trained_models/wait_time_model.joblib` and `reports/` |
| `generate_triage_dataset.py` | Creates the patient dataset (age, vitals, symptoms, priority) |
| `train_triage_model.py` | Trains and compares the triage models; writes `trained_models/triage_model.joblib` and `reports/` |
| `simulate_queue.py` | Runs 5 policies on the same simulated patient queue (`reports/simulation_*`) |
| `reports/` | Metrics (`.json`), tables (`.csv`) and graphs (`.png`) for the report's Results chapter |

The triage safety rules are in `backend/app/services/triage_rules.py`. Training and the backend both use that same file.

---

# Model 1: Wait-time prediction

**Input (10 features).** The backend builds these from the live database:

| Feature | Meaning |
|---|---|
| `patients_ahead` | How many patients are waiting before you |
| `serving`, `serving_elapsed` | Is someone inside? For how many minutes? |
| `elderly_ahead` | How many patients aged 60+ are before you |
| `doctor_avg_consult` | The doctor's configured average consultation time |
| `recent_pace` | Real average of the last 5 patients today |
| `completed_today` | How many patients have finished today |
| `hour_of_day`, `day_of_week`, `department` | Time, day and department |

**Output:** an estimate (median) and a 10% to 90% range (for example "usually 12 to 31 minutes").

**Dataset:** 12 doctors, 6 departments, 240 days, about 40,000 patients, about 81,000 queue snapshots.
Assumptions: patients arrive as a Poisson process (the rush is at 10 to 12, and Monday is the busiest day). Consultation time is lognormal (depends on the department). Patients aged 60+ take 25% longer, and new patients take 30% longer. The doctor's "configured average" differs from the real average by up to 15%.

**Evaluation:** the data is split by day (64% train, 16% validation, 20% test). A random split is not used, because rows from the same day would leak between the sets.
The model is chosen on the validation set, and the test set is used only once. The comparison is with the old formula `(patients ahead, including the one being served) x doctor's average`.

## Results (test: 48 days, 15,901 snapshots)

| Model | MAE (min) | RMSE | R2 | Within 5 min (%) |
|---|---|---|---|---|
| Old formula | 6.55 | 11.23 | 0.87 | 57.4 |
| Linear Regression | 6.52 | 10.44 | 0.89 | 54.3 |
| Random Forest | 6.04 | 10.27 | 0.89 | 58.7 |
| **Gradient Boosting (chosen)** | **5.83** | **10.17** | **0.89** | **61.6** |

- Compared with the formula, **MAE is 10.9% lower** (your numbers may differ by 1 to 2% because of library versions). The improvement is moderate: each consultation time is random, so no model can go below a certain error. That is why a **range** is also shown.
- Range: the actual wait fell inside the 10% to 90% range **79.9%** of the time (target 80%). The average width of the range is 16 minutes.
- MAE by queue length (formula, then model): 1 to 2 ahead: 5.58 then 5.09 | 3 to 5 ahead: 10.47 then 9.42 | 6 to 10 ahead: 17.17 then 13.65 | **11+ ahead: 21.17 then 23.76 (the model is weaker here; only 149 rows)**.
- The most important feature is `patients_ahead`, then `serving` and `doctor_avg_consult`.

---

# Model 2: Triage (urgency)

**Input (16 values):** age, heart rate, blood pressure (upper and lower), temperature, oxygen (SpO2), pain (0 to 10), and 9 symptoms (chest pain, shortness of breath, severe bleeding, unconsciousness, stroke signs, seizure, severe abdominal pain, injury, persistent vomiting).
**Output:** 1 Critical, 2 High, 3 Medium, 4 Low, with a probability for each class.

**Dataset:** 30,000 patients (Critical 6.7%, High 19.4%, Medium 35.6%, Low 38.4%). To keep it close to reality:
the classes overlap. 12% of Critical patients have normal-looking vitals (for example an early heart attack or stroke), and some have no symptoms at all (impossible to catch). 6% of Low patients have abnormal vitals (for example anxiety or fever). 8% of labels disagree between nurses and doctors. Children (under 12) have different vitals ranges.

## 3 design decisions

**1. Mistakes do not cost the same (cost matrix).** Calling a Critical patient Low is much worse than calling a Low patient Medium.
The priority is chosen from the model's probabilities so that the *expected loss* is lowest. Under-triage (calling someone less urgent than they are) is expensive: x10 for Critical, x5 for High, x2 for Medium, per level. Over-triage (calling someone more urgent) costs x1 per level.

**2. Safety rules (separate from the model).** Simple, fixed rules, for example: oxygen below 85% = Critical, and chest pain = at least High.
The final result = the more urgent of (model, rules). At first the Critical rules were too strict. Validation showed that about half of those patients were really High, so the rules were relaxed. Now most abnormal vitals give a "High" floor, and "Critical" is used only for the most serious signs.

**3. Staff override and audit log.** A doctor or nurse can change the priority (a reason is required). Every triage and every override is saved in the `triage_audit` table (who, when, what).

## Results (test: 6,000 patients, never seen by the model during training)

| System | Accuracy % | Critical recall % | High recall % | Under-triage % | Over-triage % | Critical/High called Medium/Low % | Mean cost |
|---|---|---|---|---|---|---|---|
| All Medium (no triage) | 35.6 | 0.0 | 0.0 | 26.0 | 38.4 | 100.0 | 2.69 |
| Safety rules only | 46.4 | 60.8 | 65.3 | 7.2 | 46.4 | 18.5 | 1.01 |
| Model (argmax) | 76.2 | 64.8 | 71.3 | 14.5 | 9.3 | 19.4 | 0.79 |
| Model (cost-sensitive) | 68.4 | 85.8 | 68.2 | 7.6 | 24.0 | 6.7 | **0.58** |
| **Model + safety rules (FINAL)** | 63.8 | **86.3** | 67.2 | **6.7** | 29.5 | **5.8** | 0.61 |

(Under-triage = calling a patient less urgent than they really are; over-triage = calling them more urgent; a lower mean cost is better.)

Confusion matrix of the final system (rows = actual, columns = predicted):

| | Critical | High | Medium | Low |
|---|---|---|---|---|
| actual Critical | 346 | 49 | 6 | 0 |
| actual High | 297 | 780 | 78 | 6 |
| actual Medium | 65 | 558 | 1251 | 263 |
| actual Low | 30 | 177 | 643 | 1451 |

Recall: Critical 86.3%, High 67.2%, Medium 58.5%, Low 63.1%. Precision: Critical 46.9%, High 49.9%, Medium 63.2%, Low 84.4%.

**The real benefit of the safety rules** (actual Critical patients called Medium or Low):

| Case | % |
|---|---|
| Model alone | 2.74 |
| Model + safety rules | **1.50** |
| Broken model (says "Low" for half of the cases) | 50.9 |
| Broken model + safety rules | **3.0** |

## Points to understand honestly

1. **Accuracy was deliberately lowered** (argmax 76% down to 64%) so that Critical recall rises from 65% to 86%. Calling someone more urgent is considered less harmful than missing an emergency. The cost: more than half of the "Critical" alarms are actually High patients (precision 47%), and staff review them.
2. **On this synthetic data, the rules do not raise the overall accuracy** (over-triage rises from 24% to 29.5%, and the mean cost rises slightly). Their job is to prevent the worst mistakes and to protect the system if the model fails (see the table above).
3. **55 of 401 Critical patients were missed.** In 12 of those, no symptom was ticked (some cases are hidden like this in reality too).
4. **The data is synthetic, and the labels come from assumptions I made**, not from real doctors. These numbers apply only to this simulation. A real hospital will get different results, and validation with doctors is required.
5. The safety rule thresholds are simple, not a clinical guideline (there are no separate thresholds for children, and the set is very small).
6. An untriaged patient is given priority Medium. A patient triaged as Low moves behind Medium patients, but **aging** stops them from waiting forever (a Medium patient who arrived more than 10 tokens later cannot be overtaken).
7. The wait-time model was trained on FCFS data. In the priority queue it still works from "patients ahead of you", but this needs to be checked in a separate simulation.

## Viva questions

- **What is the cost-sensitive decision?** Each mistake has a different cost, so we choose the priority with the lowest expected loss, not just the highest probability.
- **Why is accuracy lower?** For safety: catching Critical patients matters more.
- **What if the AI makes a mistake?** Safety rules, staff override (with the audit log), and if the model fails, only the rules are used.
- **Why not a random split (wait time)?** Rows from the same day are related, so a random split leaks information.
- **Why is the data not real?** Privacy. With real data, the same columns can be filled in and the model retrained.

---

# Simulation: old way (FCFS) vs new system

`simulate_queue.py` runs 5 policies on the same simulated patient queue (200 days, 33,283 patients, 12 doctors, 6 departments).
**Common random numbers:** every policy gets exactly the same patients, the same arrival times and the same random consultation times, so the difference comes only from the policy.

| Policy | Meaning |
|---|---|
| A. FCFS + random doctor (old way) | The old way: first come, first served, and the patient picks one of the 2 doctors of the department at random |
| B. FCFS + doctor suggestion | Reception suggests the doctor with the shortest wait; the queue is still FCFS |
| C. Priority + correct triage | Priority queue with perfect triage (the upper limit) |
| D. Priority + AI triage | Priority queue, triage by the AI model and safety rules, random doctor |
| E. Priority + AI triage + suggestion (new system) | The full new system |

The priority rule is the same as in the real system (`backend/app/services/queue.py`): Critical, then High, then Medium and Low with aging. A test (`tests/test_simulation.py`) checks that the simulation's order matches the real app exactly.

## Results (average wait, minutes)

| Policy | Overall average | 90% of patients wait less than | Critical | High | Medium | Low | Critical seen within 10 min (%) |
|---|---|---|---|---|---|---|---|
| A. Old way | 13.5 | 38.9 | 13.0 | 13.2 | 13.9 | 13.4 | 65.4 |
| B. FCFS + suggestion | 8.1 | 24.6 | 7.4 | 8.1 | 8.5 | 8.0 | 77.9 |
| C. Priority + correct triage | 14.7 | 41.4 | 4.3 | 6.0 | 12.3 | 23.2 | 85.4 |
| D. Priority + AI triage | 14.4 | 39.6 | 5.0 | 7.2 | 13.7 | 20.5 | 83.1 |
| **E. New system** | **8.6** | **20.9** | **3.5** | **4.8** | **8.2** | **11.9** | **87.7** |

Difference from the old way (A), with a 95% confidence interval (paired difference over 200 days):

| Policy | Overall average (min) | Critical average (min) |
|---|---|---|
| B | -5.2 +/- 0.3 | -5.2 +/- 0.7 |
| C | +1.1 +/- 0.1 | -7.7 +/- 1.1 |
| D | +0.8 +/- 0.1 | -7.1 +/- 1.1 |
| E | -4.8 +/- 0.3 | -8.6 +/- 1.1 |

## What the results show

1. **In the new system (E), the overall average wait is 36% lower** (13.5 down to 8.6 minutes), and **the Critical wait is 73% lower** (13.0 down to 3.5 minutes). Critical patients seen within 10 minutes rise from 65% to 88%.
2. **The doctor suggestion reduces the overall wait the most** (B: -5.2 minutes, about 39%).
3. **A priority queue alone (C, D) does not reduce the average wait**; it increases it slightly (+0.8). It moves waiting from urgent patients to less urgent ones: Critical goes from 13.0 to 5.0, but Low goes from 13.4 to 20.5 (the 90th percentile for Low patients rises from 38 to 65 minutes, and the longest wait of the day from 87 to 138 minutes). Aging stops Low patients from waiting forever, but it does not remove the extra wait.
4. **In E, the Low-priority wait is lower than in A (11.9 vs 13.4)** because the doctor suggestion balances the load. It is still higher than in B (8.0): giving urgent patients priority costs Low-priority patients a little extra wait (and the overall average is 0.5 minutes higher than B: 8.6 vs 8.1).
5. **The cost of AI triage mistakes is small**: Critical wait 5.0 (AI) vs 4.3 (perfect triage).

## Assumptions and limits (write them in the report)

1. **This is a simulation, not a real hospital.** The results depend on these assumptions. They do not prove the same benefit in a real hospital. They show how the design behaves, and who gains and who loses.
2. **In the old way, the patient picks one of the 2 doctors of the department at random.** Much of the benefit of the doctor suggestion comes from this assumption. If a real hospital's reception already balances the load well, the benefit will be smaller.
3. **The patients and the triage model come from the same synthetic generator**, so the AI triage looks better here than it would with real patients (optimistic).
4. The doctor suggestion uses the old formula (the configured average), not the AI wait-time model.
5. Triage time (taking vitals) is not counted. A patient being treated is not interrupted for an emergency (non-preemptive). Patients always accept the suggestion. There are no no-shows or cancellations.
6. Consultation time depends on priority (Critical x1.4, High x1.15, Low x0.8), and x1.25 for patients aged 60+. These are my assumptions, not real data.
7. Waiting time = from arrival until the doctor calls the patient. The arrival time of online tokens is not saved in the real system.

## Viva questions (simulation)

- **Why did the average wait not fall with the priority queue?** The doctor's workload stays the same. Priority only changes the order: waiting moves from urgent patients to less urgent ones. That is why the doctor suggestion is needed together with priority.
- **What about Low-priority patients?** Aging stops them from waiting forever, but their wait still increases (D: 13.4 to 20.5). In the new system (E), the doctor suggestion makes their wait lower than before (11.9).
- **Priority without a fair share?** The Critical wait still falls (13.0 to 5.0), but Low-priority patients lose out.
- **Why are the results reliable?** 200 days, every policy gets exactly the same patients (common random numbers), paired differences with confidence intervals, and tests that check the simulation's order against the real app (I also checked by introducing deliberate bugs).
- **Will this also happen in a real hospital?** Unknown. This is a simulation. Checking it with real data and a pilot is future work.
