"""Triage SAFETY RULES: clear, limited rules that run separately from the AI model.

Why: the AI can make mistakes (or be switched off). The job of the rules is that an obviously seriously ill patient never
Medium/Low me na reh jaye. Final priority = zyada urgent (model, rules).

Design principle:
  * Most abnormal vitals/symptoms give a "High" floor.
  * "Critical" is only for extreme and clear signs (very low oxygen, very low BP, unconsciousness...).
    The difference between Critical and High is left to the model and the staff. (At first the Critical rules were stricter,
    validation showed that about 50% of those patients were really High, so they were relaxed.)
  * These rules do not raise the overall accuracy; they prevent the most dangerous mistake (calling a Critical patient Medium/Low).

NOTE: these are SIMPLIFIED rules for a student project, not a real clinical guideline.
In a real hospital, doctors must validate them.

This file is plain Python (no database or AI library), so both the backend and the ml/ training use it.
"""

PRIORITY_LABELS = {1: "Critical", 2: "High", 3: "Medium", 4: "Low"}

# symptom key -> display name (the frontend uses the same keys)
SYMPTOMS = {
    "chest_pain": "Chest pain",
    "shortness_of_breath": "Shortness of breath",
    "severe_bleeding": "Severe bleeding",
    "altered_consciousness": "Unconscious / reduced consciousness / confusion",
    "stroke_signs": "Facial droop, arm or speech weakness",
    "seizure": "Seizure",
    "severe_abdominal_pain": "Severe abdominal pain",
    "injury": "Injury / accident",
    "persistent_vomiting": "Persistent vomiting",
}

VITAL_KEYS = ["heart_rate", "bp_systolic", "bp_diastolic", "temperature", "spo2", "pain_level"]


def is_child(age: int) -> bool:
    return age < 12


def evaluate_rules(age: int, vitals: dict, symptoms) -> list[tuple[int, str]]:
    """The rules that apply: [(minimum priority, reason)]. 1 = Critical (most urgent)."""
    hr, sbp, dbp = vitals["heart_rate"], vitals["bp_systolic"], vitals["bp_diastolic"]
    temp, spo2, pain = vitals["temperature"], vitals["spo2"], vitals["pain_level"]
    s = set(symptoms)
    child = is_child(age)
    hits: list[tuple[int, str, str]] = []

    # ---- Critical (1): extreme and clear signs only ----
    if spo2 < 85:
        hits.append((1, "spo2", f"Oxygen (SpO2) is {spo2}%, very low"))
    if sbp < (60 if child else 80):
        hits.append((1, "bp_low", f"Systolic BP is {sbp}, very low (risk of shock)"))
    if (child and (hr > 190 or hr < 55)) or (not child and (hr > 150 or hr < 40)):
        hits.append((1, "hr", f"Heart rate {hr}/min, in the dangerous range"))
    if "altered_consciousness" in s:
        hits.append((1, "altered_consciousness", "Unconscious or reduced consciousness"))
    if "severe_bleeding" in s and sbp < 90:
        hits.append((1, "severe_bleeding", "Severe bleeding with low blood pressure"))

    # ---- High (2): abnormal vitals or dangerous symptoms ----
    if spo2 < 94:
        hits.append((2, "spo2", f"Oxygen (SpO2) is {spo2}%, below normal"))
    if sbp < (70 if child else 90):
        hits.append((2, "bp_low", f"Systolic BP is {sbp}, low"))
    if (child and (hr > 170 or hr < 60)) or (not child and (hr > 120 or hr < 50)):
        hits.append((2, "hr", f"Heart rate {hr}/min, outside the normal range"))
    if "chest_pain" in s:
        hits.append((2, "chest_pain", "Chest pain"))
    if "severe_bleeding" in s:
        hits.append((2, "severe_bleeding", "Severe bleeding"))
    if "seizure" in s:
        hits.append((2, "seizure", "Seizure"))
    if "stroke_signs" in s:
        hits.append((2, "stroke_signs", "Signs of a stroke (needs urgent treatment)"))
    if temp >= 39.5 or temp < 35:
        hits.append((2, "temp", f"Temperature {temp} C, in the dangerous range"))
    if sbp >= 180 or dbp >= 120:
        hits.append((2, "bp_high", f"BP {sbp}/{dbp}, very high"))
    if pain >= 9:
        hits.append((2, "pain", f"Pain {pain}/10, severe"))

    # ---- Medium (3) ----
    if "shortness_of_breath" in s:
        hits.append((3, "shortness_of_breath", "Shortness of breath"))
    if "injury" in s:
        hits.append((3, "injury", "Injury / accident"))
    if "severe_abdominal_pain" in s:
        hits.append((3, "severe_abdominal_pain", "Severe abdominal pain"))
    if temp >= 38.5:
        hits.append((3, "temp", f"Fever {temp} C"))
    if pain >= 7:
        hits.append((3, "pain", f"Pain {pain}/10"))

    # For one topic (such as oxygen), keep only the most urgent reason
    best: dict[str, tuple[int, str]] = {}
    for floor, topic, message in hits:
        if topic not in best or floor < best[topic][0]:
            best[topic] = (floor, message)
    return sorted(best.values(), key=lambda h: h[0])


def rule_floor(age: int, vitals: dict, symptoms) -> tuple[int, list[str]]:
    """(priority from the rules, reasons). If no rule applies, priority 4 (no urgency from the rules)."""
    hits = evaluate_rules(age, vitals, symptoms)
    if not hits:
        return 4, []
    return hits[0][0], [reason for _, reason in hits]


def abnormal_findings(age: int, vitals: dict) -> list[str]:
    """Vitals outside the normal range (to show to staff)."""
    child = is_child(age)
    hr, sbp = vitals["heart_rate"], vitals["bp_systolic"]
    temp, spo2, pain = vitals["temperature"], vitals["spo2"], vitals["pain_level"]
    out = []
    lo, hi = (70, 130) if child else (60, 100)
    if hr < lo:
        out.append(f"Low heart rate ({hr})")
    elif hr > hi:
        out.append(f"High heart rate ({hr})")
    lo, hi = (80, 120) if child else (90, 140)
    if sbp < lo:
        out.append(f"Low BP ({sbp})")
    elif sbp > hi:
        out.append(f"High BP ({sbp})")
    if spo2 < 95:
        out.append(f"Low oxygen ({spo2}%)")
    if temp >= 38.0:
        out.append(f"Fever ({temp} C)")
    elif temp < 36.0:
        out.append(f"Low temperature ({temp} C)")
    if pain >= 7:
        out.append(f"Severe pain ({pain}/10)")
    return out
