# AI Models (ml folder)

Is folder me project ke **do AI models** aur ek **simulation** hain:

| Model | Kya karta hai | Kahan use hota hai |
|---|---|---|
| **1. Wait-time prediction** | Patient ko kitne minute intezar karna paray ga (andaza + range) | Live Queue page, Doctor/Reception panel |
| **2. Triage (urgency)** | Patient kitna urgent hai: Critical / High / Medium / Low | Triage form, aur queue ki tarteeb |

> **Dono models SYNTHETIC (banawati) data par train hue hain, asli patients par nahi.** Report aur viva me ye clearly bata dein.
> Triage model clinically validate **nahi** hua. Ye sirf **decision support** hai, aur final faisla hamesha doctor/nurse ka hai.

## Chalane ka tareeqa

Project ke main folder se (backend ki `venv` active ho):

    pip install -r ml/requirements.txt

    python ml/generate_dataset.py            # wait-time dataset (2 second)
    python ml/train_wait_model.py            # wait-time model (20-30 second)

    python ml/generate_triage_dataset.py     # triage dataset (2 second)
    python ml/train_triage_model.py          # triage model (30-40 second)
    python ml/simulate_queue.py              # FCFS vs naye system ka simulation (20-30 second)

Windows par ye sab ek saath: `train_models.bat` (main folder me). Phir backend restart karein.
Model file na ho to system **band nahi hota**: wait-time purane formula se, aur triage sirf safety rules se chalta hai.

## Files

| File | Kaam |
|---|---|
| `generate_dataset.py` | OPD queue simulate karke wait-time dataset banata hai |
| `train_wait_model.py` | Wait-time models train/compare karta hai, `trained_models/wait_time_model.joblib` aur `reports/` banata hai |
| `generate_triage_dataset.py` | Patients (umar, vitals, alamaat, priority) ka dataset banata hai |
| `train_triage_model.py` | Triage models train/compare karta hai, `trained_models/triage_model.joblib` aur `reports/` banata hai |
| `simulate_queue.py` | 5 policies ko ek jaisi simulated patient queue par chalata hai (`reports/simulation_*`) |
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

---

# Simulation: purana tareeqa (FCFS) vs naya system

`simulate_queue.py` ek jaisi simulated patient queue (200 din, 33,283 patients, 12 doctors, 6 departments) par 5 policies chalata hai.
**Common random numbers**: sab policies ko bilkul wahi patients, wahi arrival waqt aur wahi consultation ka random waqt milta hai, is liye farq sirf policy ka hota hai.

| Policy | Matlab |
|---|---|
| A. FCFS + random doctor (old way) | Purana tareeqa: pehle aaya pehle gaya, aur patient department ke 2 doctors me se koi ek (random) chunta hai |
| B. FCFS + doctor suggestion | Reception sab se kam intezar wala doctor batati hai, queue FCFS |
| C. Priority + correct triage | Priority queue, triage bilkul sahi (upar ki hadd) |
| D. Priority + AI triage | Priority queue, triage AI model + safety rules se, random doctor |
| E. Priority + AI triage + suggestion (new system) | Poora naya system |

Priority queue ka usool asli system wala hai (`backend/app/services/queue.py`): Critical phir High, phir Medium/Low aging ke saath. Ek test (`tests/test_simulation.py`) check karta hai ke simulation ka order asli app se bilkul mel khata hai.

## Natija (average intezar, minute)

| Policy | Sab ka avg | 90% patients is se kam | Critical | High | Medium | Low | Critical 10 min ke andar % |
|---|---|---|---|---|---|---|---|
| A. Purana | 13.5 | 38.9 | 13.0 | 13.2 | 13.9 | 13.4 | 65.4 |
| B. FCFS + suggestion | 8.1 | 24.6 | 7.4 | 8.1 | 8.5 | 8.0 | 77.9 |
| C. Priority + sahi triage | 14.7 | 41.4 | 4.3 | 6.0 | 12.3 | 23.2 | 85.4 |
| D. Priority + AI triage | 14.4 | 39.6 | 5.0 | 7.2 | 13.7 | 20.5 | 83.1 |
| **E. Naya system** | **8.6** | **20.9** | **3.5** | **4.8** | **8.2** | **11.9** | **87.7** |

Purane (A) ke muqable farq, 95% confidence interval ke saath (200 din ka paired farq):

| Policy | Sab ka avg (min) | Critical ka avg (min) |
|---|---|---|
| B | -5.2 +/- 0.3 | -5.2 +/- 0.7 |
| C | +1.1 +/- 0.1 | -7.7 +/- 1.1 |
| D | +0.8 +/- 0.1 | -7.1 +/- 1.1 |
| E | -4.8 +/- 0.3 | -8.6 +/- 1.1 |

## Kya samajh aata hai

1. **Naye system (E) me sab ka average intezar 36% kam** (13.5 se 8.6 minute) aur **Critical ka 73% kam** (13.0 se 3.5 minute). Critical patients jo 10 minute ke andar dekhe gaye: 65% se 88%.
2. **Doctor ka mashwara sab ka intezar sab se zyada kam karta hai** (B: -5.2 minute, lagbhag 39%).
3. **Sirf priority queue (C, D) average intezar kam nahi karti**, balkay thora barhati hai (+0.8). Wo intezar urgent patient se kam urgent patient ki taraf bhej deti hai: Critical 13.0 se 5.0, lekin Low 13.4 se 20.5 (90% Low patients ka intezar 38 se 65 minute, din ka sab se lamba intezar 87 se 138 minute). Aging isay rokti hai magar khatam nahi karti.
4. **E me Low patient ka intezar A se kam hai (11.9 vs 13.4)**, kyunke doctor ka mashwara load barabar karta hai. Lekin B se zyada hai (8.0): urgent patients ko pehle dekhne ki qeemat Low patient ka thora zyada intezar hai (aur sab ka average B se 0.5 minute zyada: 8.6 vs 8.1).
5. **AI triage ki ghaltiyon ki qeemat chhoti hai**: Critical ka intezar 5.0 (AI) vs 4.3 (bilkul sahi triage).

## Assumptions aur Hadood (report me zaroor likhein)

1. **Ye simulation hai, asli hospital nahi.** Natija in assumptions par hai, aur ye sabit nahi karta ke asli hospital me itna faida hoga. Ye tareeqe aur uski qeemat (kis ko faida, kis ko nuqsan) dikhata hai.
2. **Purane tareeqe me patient department ke 2 doctors me se random chunta hai.** Doctor ke mashwara wale faide ka bara hissa isi assumption se aata hai. Agar asli hospital me reception pehle se behtar taqseem karti hai to ye faida kam hoga.
3. **Patients aur triage model ek hi synthetic generator se aaye hain**, is liye AI triage yahan asli patients se behtar chalta hai (optimistic).
4. Doctor ka mashwara purane formula se nikalta hai (likha hua average), AI wait-time model se nahi.
5. Triage ka waqt (vitals lena) nahi ginta, emergency me chalte hue patient ko beech me rokna nahi hota (non-preemptive), patient mashwara maan leta hai, koi no-show ya cancel nahi.
6. Consultation ka waqt priority ke hisab se tay hai (Critical x1.4, High x1.15, Low x0.8), umar 60+ par x1.25. Ye meri assumptions hain, asli data nahi.
7. Intezar = patient ke aane se doctor ke bulane tak. Online token me aane ka waqt asli system me save nahi hota.

## Viva ke sawal (simulation)

- **Priority queue se average intezar kam kyun nahi hua?** Doctor ka kaam utna hi hai. Priority sirf tarteeb badalti hai, intezar urgent se kam urgent patient ki taraf jata hai. Isi liye sirf priority nahi, doctor ka mashwara bhi zaroori hai.
- **Low patient ka kya?** Aging se wo bhooka nahi marta, lekin uska intezar barhta hai (D me 13.4 se 20.5). Naye system (E) me doctor ke mashwara ki wajah se wo purane se bhi kam (11.9) hai.
- **Taqseem ke baghair priority ka faida?** Critical ka intezar phir bhi kam hota hai (13.0 se 5.0), magar Low patient ko nuqsan hota hai.
- **Natija bharosemand kyun hai?** 200 din, har policy ko bilkul wahi patients (common random numbers), paired farq confidence interval ke saath, aur tests jo simulation ke order ko asli app se milate hain (jaan boojh kar ghalti daal kar bhi check kiya).
- **Kya ye asli hospital me bhi hoga?** Pata nahi. Ye simulation hai. Isay asli data aur pilot se jaanchna Future Work hai.
