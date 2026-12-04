"""AI wait-time model ko load karke prediction deta hai.

Model backend/ml/trained_models/wait_time_model.joblib me hota hai (backend/ml/train_wait_model.py banata hai).
Agar model file na mile ya load na ho, to yahan se None wapas aata hai aur queue purane formula par chalti hai.
Is liye system kabhi model ki wajah se band nahi hota.
"""
import logging
import os
import threading
from pathlib import Path

import pandas as pd

log = logging.getLogger("wait_model")

# backend/app/services/wait_model.py  ->  parents[3] = smart-hospital folder
ROOT = Path(__file__).resolve().parents[3]
MODEL_PATH = Path(os.getenv("WAIT_MODEL_PATH", ROOT / "backend" / "ml" / "trained_models" / "wait_time_model.joblib"))
MAX_WAIT_MINUTES = 480

_lock = threading.Lock()
_bundle = None
_tried = False


def _load():
    """Model sirf ek baar load hota hai."""
    global _bundle, _tried
    with _lock:
        if _tried:
            return _bundle
        _tried = True
        if not MODEL_PATH.exists():
            log.warning("AI model nahi mila (%s). Wait-time purane formula se nikalega.", MODEL_PATH)
            return None
        try:
            import joblib
            _bundle = joblib.load(MODEL_PATH)
            log.info("AI wait-time model load ho gaya: %s", _bundle.get("model_name"))
        except Exception:
            log.exception("AI model load nahi hua, formula use hoga.")
            _bundle = None
        return _bundle


def reset():
    """Testing ke liye: model dobara load karwane ke liye."""
    global _bundle, _tried
    with _lock:
        _bundle, _tried = None, False


def is_available() -> bool:
    return _load() is not None


def predict_waits(rows: list[dict]):
    """Har row (queue ki halat) ke liye (andaza, kam se kam, zyada se zyada) minutes me.
    Model na ho ya koi masla ho to None wapas aata hai."""
    bundle = _load()
    if bundle is None or not rows:
        return None
    try:
        X = pd.DataFrame(rows)[bundle["features"]]
        point = bundle["pipeline"].predict(X)
        low = bundle["pipeline_low"].predict(X)
        high = bundle["pipeline_high"].predict(X)
    except Exception:
        log.exception("AI prediction fail hui, formula use hoga.")
        return None

    result = []
    for row, p, lo, hi in zip(rows, point, low, high):
        p = min(max(float(p), 0.0), MAX_WAIT_MINUTES)
        lo = min(max(float(lo), 0.0), p)
        hi = min(max(float(hi), p), MAX_WAIT_MINUTES)
        if row["patients_ahead"] + row["serving"] == 0:   # khali queue: intezar nahi
            lo, hi = 0.0, p
        result.append((p, lo, hi))
    return result
