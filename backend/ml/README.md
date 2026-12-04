# AI Models (`backend/ml` folder)

Is folder me project ke **do AI models** hain:

| Model | Kya karta hai | Kahan use hota hai |
|---|---|---|
| **1. Wait-time prediction** | Patient ko kitne minute intezar karna paray ga (andaza + range) | Live Queue page, Doctor/Reception panel |
| **2. Triage (urgency)** | Patient kitna urgent hai: Critical / High / Medium / Low | Triage form, aur queue ki tarteeb |

> **Dono models SYNTHETIC (banawati) data par train hue hain, asli patients par nahi.** Report aur viva me ye clearly bata dein.
> Triage model clinically validate **nahi** hua. Ye sirf **decision support** hai, aur final faisla hamesha doctor/nurse ka hai.

## Chalane ka tareeqa

`backend` folder se (usi folder ki `venv` active ho):

    pip install -r ml/requirements.txt

    python ml/generate_dataset.py            # wait-time dataset (2 second)
    python ml/train_wait_model.py            # wait-time model (20-30 second)

    python ml/generate_triage_dataset.py     # triage dataset (2 second)
    python ml/train_triage_model.py          # triage model (30-40 second)

Windows par ye sab ek saath: `train_models.bat` (project ke main folder me). Phir backend restart karein.
Model file na ho to system **band nahi hota**: wait-time purane formula se, aur triage sirf safety rules se chalta hai.

## Files

| File | Kaam |
|---|---|
| `generate_dataset.py` | OPD queue simulate karke wait-time dataset banata hai |
| `train_wait_model.py` | Wait-time models train/compare karta hai, `trained_models/wait_time_model.joblib` aur `reports/` banata hai |
| `generate_triage_dataset.py` | Patients (umar, vitals, alamaat, priority) ka dataset banata hai |
| `train_triage_model.py` | Triage models train/compare karta hai, `trained_models/triage_model.joblib` aur `reports/` banata hai |
| `reports/` | Metrics (`.json`), tables (`.csv`) aur graphs (`.png`): report ke "Results" chapter me lagayein |

Triage ke safety rules `backend/app/services/triage_rules.py` me hain, training aur backend dono wahi file use karte hain.

---

# Model 1: Wait-time prediction

**Input (10 features)**, backend me ye live database se banti hain:

| Feature | Matlab |
|---|---|
| `patients_ahead` | Aap se pehle kitne waiting hain |
| `serving`, `serving_elapsed` | Koi andar hai? Us ko kitne minute ho gaye |
| `elderly_ahead` | Aap se pehle 60+ saal ke kitne |
| `doctor_avg_consult` | Doctor ka likha hua average waqt |
| `recent_pace` | Aaj ke aakhri 5 patients ka asal average |
| `completed_today` | Aaj kitne nipta chuke |
| `hour_of_day`, `day_of_week`, `department` | Waqt, din, department |

**Output:** andaza (median) aur 10%-90% range ("aam tor par 12 se 31 minute").

**Dataset:** 12 doctors, 6 departments, 240 din, ~40,000 patients, ~81,000 queue snapshots.
Assumptions: patients Poisson process se aate hain (10-12 baje sab se zyada rush, Monday sab se busy); consultation ka waqt lognormal
(department ke hisab se), 60+ patient par 25% zyada, naye patient par 30% zyada; doctor ka "likha hua average" asli se 15% tak alag.

**Evaluation:** din ke hisab se split (64% train / 16% validation / 20% test), random split nahi (ek hi din ke rows leak karte hain).
Model ka chunav validation par, test sirf ek baar. Muqabla purane formula `(andar wale + pehle waiting) x doctor ka average` se.

## Natija (test: 48 din, 15,901 snapshots)

| Model | MAE (min) | RMSE | R2 | 5 min ke andar % |
|---|---|---|---|---|
| Purana formula | 6.55 | 11.23 | 0.87 | 57.4 |
| Linear Regression | 6.52 | 10.44 | 0.89 | 54.3 |
| Random Forest | 6.04 | 10.27 | 0.89 | 58.7 |
| **Gradient Boosting (chuna gaya)** | **5.83** | **10.17** | **0.89** | **61.6** |

- Formula ke muqable **MAE 10.9% kam** (library versions ki wajah se aap ke numbers 1-2% idhar udhar ho sakte hain). Behtari moderate hai: har consultation ka waqt random hota hai, koi model ek hadd se neeche nahi ja sakta. Isi liye **range** bhi di jati hai.
- Range: asal wait **79.9%** dafa 10%-90% range ke andar aayi (hadaf 80%), range ki average chorai 16 minute.
- MAE queue ki length ke hisab se (formula se model): 1-2 pehle: 5.58 se 5.09 | 3-5 pehle: 10.47 se 9.42 | 6-10 pehle: 17.17 se 13.65 | **11+ pehle: 21.17 se 23.76 (model kamzor, sirf 149 rows)**.
- Sab se ahem feature `patients_ahead`, phir `serving` aur `doctor_avg_consult`.

---

# Model 2: Triage (urgency)

**Input (16):** umar, dhadkan, BP (upar/neeche), bukhar, oxygen (SpO2), dard (0-10), aur 9 alamaat (seene me dard, saans ki takleef, shadeed khoon behna, behoshi, stroke ki alamat, daura, pet me shadeed dard, chot, musalsal ulti).
**Output:** 1 Critical, 2 High, 3 Medium, 4 Low, saath me har class ka imkaan.

**Dataset:** 30,000 patients (Critical 6.7%, High 19.4%, Medium 35.6%, Low 38.4%). Haqeeqat se qareeb rakhne ke liye:
classes aapas me overlap karti hain; 12% Critical patients ke vitals normal dikhte hain (jaise shuru ka heart attack ya stroke), kuch ki koi alamat bhi nahi (pakadna na-mumkin);
6% Low patients ke vitals kharab (ghabrahat, bukhar); 8% labels me nurses/doctors ka ikhtilaf; bachon (12 saal se kam) ke vitals alag.

## 3 design faislay

**1. Ghalti ki qeemat barabar nahi (cost matrix).** Critical ko Low kehna, Low ko Medium kehne se bohat bura hai.
Model ke probabilities se wo priority chuni jati hai jis ka *expected nuqsan* sab se kam ho
(kam urgent samajhna mehnga: Critical ke liye x10, High x5, Medium x2 per darja; zyada urgent samajhna sasta: x1).

**2. Safety rules (model se alag).** Ginay chunay qawaid (jaise oxygen 85% se kam = Critical, seene ka dard = kam az kam High).
Final = zyada urgent (model, rules). Pehle Critical ke rules zyada sakht the, validation par dekha to unme se ~50% patients asal me High nikle, is liye narm kiye gaye:
ab zyada tar kharab vitals par floor "High" hai aur "Critical" sirf intehai alamaat par.

**3. Staff ka override aur audit log.** Doctor/nurse priority badal sakte hain (wajah likhna zaroori). Har triage aur override `triage_audit` table me save hota hai (kis ne, kab, kya).

## Natija (test: 6,000 patients, model ne kabhi nahi dekhe)

| System | Accuracy % | Critical recall % | High recall % | Under-triage % | Over-triage % | Critical/High ko Medium/Low kaha % | Mean cost |
|---|---|---|---|---|---|---|---|
| Sab Medium (triage ke baghair) | 35.6 | 0.0 | 0.0 | 26.0 | 38.4 | 100.0 | 2.69 |
| Sirf safety rules | 46.4 | 60.8 | 65.3 | 7.2 | 46.4 | 18.5 | 1.01 |
| Model (argmax) | 76.2 | 64.8 | 71.3 | 14.5 | 9.3 | 19.4 | 0.79 |
| Model (cost-sensitive) | 68.4 | 85.8 | 68.2 | 7.6 | 24.0 | 6.7 | **0.58** |
| **Model + safety rules (FINAL)** | 63.8 | **86.3** | 67.2 | **6.7** | 29.5 | **5.8** | 0.61 |

(Under-triage = patient ko asal se kam urgent samajhna; over-triage = zyada urgent samajhna; mean cost kam = behtar.)

Final system ka confusion matrix (qatar = asal, column = andaza):

| | Critical | High | Medium | Low |
|---|---|---|---|---|
| asal Critical | 346 | 49 | 6 | 0 |
| asal High | 297 | 780 | 78 | 6 |
| asal Medium | 65 | 558 | 1251 | 263 |
| asal Low | 30 | 177 | 643 | 1451 |

Recall: Critical 86.3%, High 67.2%, Medium 58.5%, Low 63.1%. Precision: Critical 46.9%, High 49.9%, Medium 63.2%, Low 84.4%.

**Safety rules ka asal faida** (asal Critical ko Medium/Low kehna):

| | % |
|---|---|
| Model akela | 2.74 |
| Model + safety rules | **1.50** |
| Kharab model (aadhe cases me "Low" kahe) | 50.9 |
| Kharab model + safety rules | **3.0** |

## Imaandari se samajhne wali baatein

1. **Accuracy jaan boojh kar kam rakhi gayi** (argmax 76% se 64%), taake Critical recall 65% se 86% ho. Ghalat alarm (zyada urgent samajhna) chhoote hue emergency se kam bura maana gaya. Is ki qeemat ye hai ke aadhe se zyada "Critical" alarm asal me High patients ke hote hain (precision 47%), jo staff review karta hai.
2. **Rules is synthetic data par aam accuracy nahi barhate** (over-triage 24% se 29.5%, mean cost thora barha). Unka kaam sab se khatarnak ghalti rokna aur model fail hone par bachana hai (upar ki table).
3. **55 / 401 Critical patients chhoot gaye**, un me se 12 me koi alamat tick nahi thi (jaise asal me bhi kuch cases chhup jate hain).
4. **Data synthetic hai aur labels meri banayi hui assumptions se aaye hain**, na ke asal doctors se. Ye numbers sirf is simulation par hain. Asli hospital me result alag hoga aur doctors se validation zaroori hai.
5. Safety rules ke thresholds sada hain, asli clinical guideline nahi (bachon ke liye alag hadein, magar bohat mukhtasar).
6. Untriaged patient ki priority Medium rakhi gayi hai. Low triage hone par patient Medium se peeche jata hai, lekin **aging** ki wajah se bhooka nahi marta (Medium patient jo us ke baad 10 se zyada token par aaye, aage nahi ja sakta).
7. Wait-time model FCFS data par train hua tha. Priority queue me bhi wo "aap se pehle kitne" dekh kar kaam karta hai, lekin ye ek alag simulation me check karna baqi hai.

## Viva ke sawal

- **Cost-sensitive faisla kya hai?** Har ghalti ki qeemat alag hai, to hum sab se kam expected nuqsan wali priority chunte hain, sirf sab se zyada probability wali nahi.
- **Accuracy kam kyun?** Safety ke liye: Critical ko pakadna zyada ahem hai.
- **AI ghalti kare to?** Safety rules, staff ka override (audit log ke saath), aur model fail ho to sirf rules.
- **Random split kyun nahi (wait-time)?** Ek hi din ke rows aapas me jure hote hain (leakage).
- **Data asli kyun nahi?** Privacy. Asli data milne par wahi columns bhar kar dobara train kar sakte hain.
