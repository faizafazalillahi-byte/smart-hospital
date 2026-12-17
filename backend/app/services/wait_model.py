"""Loads the AI wait-time model and gives predictions.

The model is in ml/trained_models/wait_time_model.joblib (created by ml/train_wait_model.py).
If the model file is missing or cannot be loaded, None is returned here and the queue uses the old formula.
So the system never stops because of the model.
"""
import logging
import os
import threading
from pathlib import Path

import pandas as pd

log = logging.getLogger("wait_model")

# backend/app/services/wait_model.py  ->  parents[3] = smart-hospital folder
ROOT = Path(__file__).resolve().parents[3]
MODEL_PATH = Path(os.getenv("WAIT_MODEL_PATH", ROOT / "ml" / "trained_models" / "wait_time_model.joblib"))
MAX_WAIT_MINUTES = 480

_lock = threading.Lock()
_bundle = None
_tried = False


def _load():
    """The model is loaded only once."""
    global _bundle, _tried
    with _lock:
        if _tried:
            return _bundle
        _tried = True
        if not MODEL_PATH.exists():
            log.warning("AI model not found (%s). Wait times will use the old formula.", MODEL_PATH)
            return None
        try:
            import joblib
            _bundle = joblib.load(MODEL_PATH)
            log.info("AI wait-time model loaded: %s", _bundle.get("model_name"))
        except Exception:
            log.exception("AI model could not be loaded, the formula will be used.")
            _bundle = None
        return _bundle


def reset():
    """For testing: to reload the model."""
    global _bundle, _tried
    with _lock:
        _bundle, _tried = None, False


def is_available() -> bool:
    return _load() is not None


def predict_waits(rows: list[dict]):
    """For each row (a queue state): (estimate, minimum, maximum) in minutes.
    If there is no model or a problem, None is returned."""
    bundle = _load()
    if bundle is None or not rows:
        return None
    try:
        X = pd.DataFrame(rows)[bundle["features"]]
        point = bundle["pipeline"].predict(X)
        low = bundle["pipeline_low"].predict(X)
        high = bundle["pipeline_high"].predict(X)
    except Exception:
        log.exception("AI prediction failed, the formula will be used.")
        return None

    result = []
    for row, p, lo, hi in zip(rows, point, low, high):
        p = min(max(float(p), 0.0), MAX_WAIT_MINUTES)
        lo = min(max(float(lo), 0.0), p)
        hi = min(max(float(hi), p), MAX_WAIT_MINUTES)
        if row["patients_ahead"] + row["serving"] == 0:   # empty queue: no wait
            lo, hi = 0.0, p
        result.append((p, lo, hi))
    return result
