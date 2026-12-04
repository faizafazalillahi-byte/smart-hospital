"""Triage ke SAFETY RULES: saaf aur ginay chunay qawaid, jo AI model se alag chalte hain.

Kyun: AI ghalti kar sakta hai (ya band ho sakta hai). Rules ka kaam ye hai ke koi saaf kharab patient kabhi
Medium/Low me na reh jaye. Final priority = zyada urgent (model, rules).

Design ka usool:
  * Zyada tar kharab vitals/alamaat par floor "High" hai.
  * "Critical" sirf intehai aur saaf alamaat par hai (bohat kam oxygen, bohat kam BP, behoshi...).
    Critical aur High ka farq model aur staff par chhoda gaya hai. (Pehle Critical ke rules zyada sakht the,
    validation par dekha to unme se ~50% patients asal me High nikle, is liye narm kiye gaye.)
  * Ye rules aam accuracy nahi barhate, wo sab se khatarnak ghalti (Critical ko Medium/Low kehna) rokte hain.

DHYAN: ye student project ke liye SADA (simplified) qawaid hain, asli clinical guideline nahi.
Asli hospital me inhe doctors se validate karwana zaroori hai.

Ye file sirf Python hai (koi database ya AI library nahi), taake backend aur ml/ training dono isi ko use karein.
"""

PRIORITY_LABELS = {1: "Critical", 2: "High", 3: "Medium", 4: "Low"}

# symptom key -> dikhane wala naam (frontend me bhi yehi keys hain)
SYMPTOMS = {
    "chest_pain": "Seene me dard",
    "shortness_of_breath": "Saans ki takleef",
    "severe_bleeding": "Shadeed khoon behna",
    "altered_consciousness": "Behoshi / hosh me kami / uljhan",
    "stroke_signs": "Chehra latakna, bazu ya zaban me kamzori",
    "seizure": "Daura (seizure)",
    "severe_abdominal_pain": "Pet me shadeed dard",
    "injury": "Chot / hadsa",
    "persistent_vomiting": "Musalsal ulti",
}

VITAL_KEYS = ["heart_rate", "bp_systolic", "bp_diastolic", "temperature", "spo2", "pain_level"]


def is_child(age: int) -> bool:
    return age < 12


def evaluate_rules(age: int, vitals: dict, symptoms) -> list[tuple[int, str]]:
    """Jo rules lagte hain: [(kam az kam priority, wajah)]. 1 = Critical (sab se zyada urgent)."""
    hr, sbp, dbp = vitals["heart_rate"], vitals["bp_systolic"], vitals["bp_diastolic"]
    temp, spo2, pain = vitals["temperature"], vitals["spo2"], vitals["pain_level"]
    s = set(symptoms)
    child = is_child(age)
    hits: list[tuple[int, str, str]] = []

    # ---- Critical (1): sirf intehai aur saaf alamaat ----
    if spo2 < 85:
        hits.append((1, "spo2", f"Oxygen (SpO2) {spo2}% hai, bohat kam"))
    if sbp < (60 if child else 80):
        hits.append((1, "bp_low", f"Upar wala BP {sbp} hai, bohat kam (shock ka khatra)"))
    if (child and (hr > 190 or hr < 55)) or (not child and (hr > 150 or hr < 40)):
        hits.append((1, "hr", f"Dil ki dhadkan {hr}/minute, khatarnak hadd me"))
    if "altered_consciousness" in s:
        hits.append((1, "altered_consciousness", "Behoshi ya hosh me kami"))
    if "severe_bleeding" in s and sbp < 90:
        hits.append((1, "severe_bleeding", "Shadeed khoon behna, saath me BP kam"))

    # ---- High (2): kharab vitals ya khatarnak alamaat ----
    if spo2 < 94:
        hits.append((2, "spo2", f"Oxygen (SpO2) {spo2}%, normal se kam"))
    if sbp < (70 if child else 90):
        hits.append((2, "bp_low", f"Upar wala BP {sbp}, kam"))
    if (child and (hr > 170 or hr < 60)) or (not child and (hr > 120 or hr < 50)):
        hits.append((2, "hr", f"Dil ki dhadkan {hr}/minute, normal se bahar"))
    if "chest_pain" in s:
        hits.append((2, "chest_pain", "Seene me dard"))
    if "severe_bleeding" in s:
        hits.append((2, "severe_bleeding", "Shadeed khoon behna"))
    if "seizure" in s:
        hits.append((2, "seizure", "Daura (seizure)"))
    if "stroke_signs" in s:
        hits.append((2, "stroke_signs", "Stroke ki alamat (jaldi ilaaj zaroori)"))
    if temp >= 39.5 or temp < 35:
        hits.append((2, "temp", f"Bukhar/temperature {temp} C, khatarnak hadd me"))
    if sbp >= 180 or dbp >= 120:
        hits.append((2, "bp_high", f"BP {sbp}/{dbp}, bohat zyada"))
    if pain >= 9:
        hits.append((2, "pain", f"Dard {pain}/10, shadeed"))

    # ---- Medium (3) ----
    if "shortness_of_breath" in s:
        hits.append((3, "shortness_of_breath", "Saans ki takleef"))
    if "injury" in s:
        hits.append((3, "injury", "Chot / hadsa"))
    if "severe_abdominal_pain" in s:
        hits.append((3, "severe_abdominal_pain", "Pet me shadeed dard"))
    if temp >= 38.5:
        hits.append((3, "temp", f"Bukhar {temp} C"))
    if pain >= 7:
        hits.append((3, "pain", f"Dard {pain}/10"))

    # Ek topic (jaise oxygen) ki sirf sab se urgent wajah rakho
    best: dict[str, tuple[int, str]] = {}
    for floor, topic, message in hits:
        if topic not in best or floor < best[topic][0]:
            best[topic] = (floor, message)
    return sorted(best.values(), key=lambda h: h[0])


def rule_floor(age: int, vitals: dict, symptoms) -> tuple[int, list[str]]:
    """(rules ke hisab se priority, wajoohat). Koi rule na lage to priority 4 (rule ki taraf se koi urgency nahi)."""
    hits = evaluate_rules(age, vitals, symptoms)
    if not hits:
        return 4, []
    return hits[0][0], [reason for _, reason in hits]


def abnormal_findings(age: int, vitals: dict) -> list[str]:
    """Vitals jo normal hadd se bahar hain (staff ko dikhane ke liye)."""
    child = is_child(age)
    hr, sbp = vitals["heart_rate"], vitals["bp_systolic"]
    temp, spo2, pain = vitals["temperature"], vitals["spo2"], vitals["pain_level"]
    out = []
    lo, hi = (70, 130) if child else (60, 100)
    if hr < lo:
        out.append(f"Dhadkan kam ({hr})")
    elif hr > hi:
        out.append(f"Dhadkan tez ({hr})")
    lo, hi = (80, 120) if child else (90, 140)
    if sbp < lo:
        out.append(f"BP kam ({sbp})")
    elif sbp > hi:
        out.append(f"BP zyada ({sbp})")
    if spo2 < 95:
        out.append(f"Oxygen kam ({spo2}%)")
    if temp >= 38.0:
        out.append(f"Bukhar ({temp} C)")
    elif temp < 36.0:
        out.append(f"Temperature kam ({temp} C)")
    if pain >= 7:
        out.append(f"Shadeed dard ({pain}/10)")
    return out
