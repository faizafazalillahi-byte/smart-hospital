"""Triage: patient priority from the AI model + safety rules (1 Critical ... 4 Low).

The AI is only an aid (decision support). The final decision belongs to the staff or doctor, who can override it.
If the model file is missing, the rules are used (the system does not stop).
"""
import logging
import os
import threading
from pathlib import Path

import numpy as np
import pandas as pd

from .triage_rules import PRIORITY_LABELS, SYMPTOMS, abnormal_findings, rule_floor

log = logging.getLogger("triage")

ROOT = Path(__file__).resolve().parents[3]
MODEL_PATH = Path(os.getenv("TRIAGE_MODEL_PATH", ROOT / "ml" / "trained_models" / "triage_model.joblib"))

_lock = threading.Lock()
_bundle = None
_tried = False


def _load():
    global _bundle, _tried
    with _lock:
        if _tried:
            return _bundle
        _tried = True
        if not MODEL_PATH.exists():
            log.warning("Triage AI model not found (%s). Only safety rules will run.", MODEL_PATH)
            return None
        try:
            import joblib
            _bundle = joblib.load(MODEL_PATH)
            log.info("Triage model loaded: %s", _bundle.get("model_name"))
        except Exception:
            log.exception("Triage model could not be loaded, only rules will run.")
            _bundle = None
        return _bundle


def reset():
    global _bundle, _tried
    with _lock:
        _bundle, _tried = None, False


def is_available() -> bool:
    return _load() is not None


def assess(age: int, vitals: dict, symptoms: list[str]) -> dict:
    """Wapas: priority (final), model_priority, rule_priority, reasons, findings, probabilities, method."""
    floor, reasons = rule_floor(age, vitals, symptoms)
    findings = abnormal_findings(age, vitals)

    model_priority, probabilities = None, None
    bundle = _load()
    if bundle is not None:
        try:
            row = {"age": age, **vitals, **{k: int(k in symptoms) for k in SYMPTOMS}}
            X = pd.DataFrame([row])[bundle["features"]]
            proba = bundle["pipeline"].predict_proba(X)[0]
            classes = bundle["classes"]
            expected_cost = proba @ np.array(bundle["cost_matrix"])          # expected loss for each estimate
            model_priority = int(classes[int(expected_cost.argmin())])
            probabilities = {PRIORITY_LABELS[c]: round(float(p), 3) for c, p in zip(classes, proba)}
        except Exception:
            log.exception("Triage prediction failed, only rules will run.")
            model_priority, probabilities = None, None

    rule_priority = floor if floor < 4 else None
    if model_priority is None:
        # No AI: use the rules if any apply, otherwise Medium (never Low without a reason)
        final, method = (floor if floor < 4 else 3), "rules"
    else:
        final, method = min(model_priority, floor), "ai+rules"

    return {
        "priority": final,
        "label": PRIORITY_LABELS[final],
        "model_priority": model_priority,
        "model_label": PRIORITY_LABELS[model_priority] if model_priority else None,
        "rule_priority": rule_priority,
        "rule_label": PRIORITY_LABELS[rule_priority] if rule_priority else None,
        "reasons": reasons,
        "findings": findings,
        "probabilities": probabilities,
        "method": method,
    }
