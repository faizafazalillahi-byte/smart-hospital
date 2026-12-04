"""
Synthetic TRIAGE dataset generator.

Har row ek patient hai: umar, vitals (dhadkan, BP, bukhar, oxygen, dard), alamaat (symptom flags) aur
"asal priority" (1 Critical, 2 High, 3 Medium, 4 Low).

Kaise banta hai: pehle patient ki asal priority chuni jati hai, phir us ke hisab se vitals aur alamaat
draw hoti hain. Haqeeqat se qareeb rakhne ke liye:
  * classes aapas me OVERLAP karti hain (Medium aur High ke vitals milte julte hain)
  * 12% Critical patients ke vitals normal dikhte hain (jaise shuru ka heart attack ya stroke), unki pehchan
    sirf alamaat se ho sakti hai, aur kuch ki to kisi se nahi (jo hamesha chhoot jayen ge)
  * 6% Low patients ke vitals kharab hote hain (ghabrahat, bukhar) magar khatra nahi
  * 8% labels me nurses/doctors ka ikhtilaf (label ek darje upar ya neeche)
  * bachon (12 saal se kam) ki dhadkan zyada aur BP kam hoti hai

ZAROORI: ye SYNTHETIC data hai, asli patients ka nahi, aur clinically validate nahi hua. Model ka accuracy
sirf is simulation par hai. Report me ye clearly likhein. Asli use ke liye hospital ka asal data aur
doctors ki validation chahiye.

Chalane ka tareeqa:   python generate_triage_dataset.py
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

SYMPTOM_KEYS = ["chest_pain", "shortness_of_breath", "severe_bleeding", "altered_consciousness",
                "stroke_signs", "seizure", "severe_abdominal_pain", "injury", "persistent_vomiting"]

# Har symptom ke hone ka imkaan, class (1..4) ke hisab se
SYMPTOM_PROB = {
    "chest_pain":            {1: 0.35, 2: 0.22, 3: 0.06,  4: 0.02},
    "shortness_of_breath":   {1: 0.45, 2: 0.25, 3: 0.08,  4: 0.02},
    "severe_bleeding":       {1: 0.20, 2: 0.10, 3: 0.02,  4: 0.004},
    "altered_consciousness": {1: 0.30, 2: 0.06, 3: 0.005, 4: 0.001},
    "stroke_signs":          {1: 0.18, 2: 0.05, 3: 0.005, 4: 0.001},
    "seizure":               {1: 0.12, 2: 0.05, 3: 0.005, 4: 0.001},
    "severe_abdominal_pain": {1: 0.08, 2: 0.15, 3: 0.08,  4: 0.02},
    "injury":                {1: 0.15, 2: 0.20, 3: 0.15,  4: 0.08},
    "persistent_vomiting":   {1: 0.06, 2: 0.12, 3: 0.10,  4: 0.04},
}
RED_FLAGS = ["chest_pain", "shortness_of_breath", "altered_consciousness", "stroke_signs", "seizure"]

# Class ka prior, umar ke hisab se: (Critical, High, Medium, Low)
PRIORS = {
    "child":   [0.04, 0.14, 0.34, 0.48],
    "adult":   [0.06, 0.18, 0.34, 0.42],
    "elderly": [0.09, 0.24, 0.35, 0.32],
}


def draw_age(rng):
    r = rng.random()
    if r < 0.18:
        return int(rng.integers(1, 12)), "child"
    if r < 0.73:
        return int(rng.integers(12, 60)), "adult"
    return int(rng.integers(60, 91)), "elderly"


def draw_vitals(rng, cls, age):
    """Class (1..4) ke hisab se vitals."""
    if cls == 1:
        hr = rng.normal(122, 24)
        sbp = rng.normal(82, 14) if rng.random() < 0.65 else rng.normal(200, 22)   # kam BP (shock) ya bohat zyada
        temp, spo2, pain = rng.normal(37.9, 1.3), rng.normal(86, 6), rng.normal(7, 2.5)
    elif cls == 2:
        hr, sbp = rng.normal(100, 16), rng.normal(135, 28)
        temp, spo2, pain = rng.normal(38.0, 0.9), rng.normal(93, 3.5), rng.normal(6, 2.3)
    elif cls == 3:
        hr, sbp = rng.normal(86, 13), rng.normal(125, 18)
        temp, spo2, pain = rng.normal(37.3, 0.6), rng.normal(96.5, 1.6), rng.normal(4, 2.0)
    else:
        hr, sbp = rng.normal(76, 10), rng.normal(121, 12)
        temp, spo2, pain = rng.normal(36.9, 0.35), rng.normal(98, 0.9), rng.normal(2, 1.7)
    if age < 12:                      # bachon me dhadkan zyada, BP kam
        hr += 25
        sbp -= 18
    dbp = sbp * 0.62 + rng.normal(0, 8)
    sbp = float(np.clip(sbp, 50, 260))
    return dict(
        heart_rate=int(np.clip(round(hr), 25, 220)),
        bp_systolic=int(round(sbp)),
        bp_diastolic=int(np.clip(round(dbp), 25, min(150, sbp - 10))),
        temperature=round(float(np.clip(temp, 34.0, 41.5)), 1),
        spo2=int(np.clip(round(spo2), 60, 100)),
        pain_level=int(np.clip(round(pain), 0, 10)),
    )


def draw_symptoms(rng, cls):
    return {k: int(rng.random() < SYMPTOM_PROB[k][cls]) for k in SYMPTOM_KEYS}


def make_patient(rng):
    age, band = draw_age(rng)
    cls = int(rng.choice([1, 2, 3, 4], p=PRIORS[band]))
    vitals_cls = cls
    symptoms = draw_symptoms(rng, cls)

    if cls == 1 and rng.random() < 0.12:          # Critical magar vitals normal (chhupa hua)
        vitals_cls = 3
        if rng.random() < 0.85:                   # zyada tar me koi red-flag alamat zaroor hoti hai
            for k in symptoms:
                if k in RED_FLAGS:
                    symptoms[k] = 0
            symptoms[str(rng.choice(RED_FLAGS))] = 1
        else:                                     # baqi me kuch bhi nazar nahi aata (pakadna na-mumkin)
            for k in RED_FLAGS:
                symptoms[k] = 0
    elif cls == 4 and rng.random() < 0.06:        # Low magar vitals kharab (ghabrahat, bukhar)
        vitals_cls = 2

    row = {"age": age, **draw_vitals(rng, vitals_cls, age), **symptoms}

    label = cls
    if rng.random() < 0.08:                       # nurses/doctors ka ikhtilaf: ek darja upar ya neeche
        label = cls + (1 if cls == 1 else -1 if cls == 4 else int(rng.choice([-1, 1])))
    row["priority"] = label
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--patients", type=int, default=30000)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--out", default=str(Path(__file__).parent / "data" / "triage_patients.csv"))
    args = parser.parse_args()

    rng = np.random.default_rng(args.seed)
    df = pd.DataFrame([make_patient(rng) for _ in range(args.patients)])
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)

    names = {1: "Critical", 2: "High", 3: "Medium", 4: "Low"}
    print(f"Triage dataset ban gaya: {args.out}")
    print(f"  Patients: {len(df):,}")
    for k, v in df["priority"].value_counts().sort_index().items():
        print(f"  {names[k]:9s}: {v:6,}  ({100 * v / len(df):.1f}%)")


if __name__ == "__main__":
    main()
