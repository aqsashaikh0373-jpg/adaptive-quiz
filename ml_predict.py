from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import joblib

from ml_features import MIN_HISTORY, make_features

MODEL_PATH = "models_saved/best_model.pkl"
_cache: Dict[str, Any] = {}


def load_model(path: str = MODEL_PATH) -> Optional[Dict[str, Any]]:
    if not os.path.exists(path):
        return None
    key = f"{path}:{os.path.getmtime(path)}"
    if key not in _cache:
        _cache.clear()
        _cache[key] = joblib.load(path)
    return _cache[key]


def predict_next_correct(
    history: List[Dict[str, Any]], next_difficulty: float, model_path: str = MODEL_PATH
) -> Optional[float]:
    """Probability the student's next attempt is correct, or None if no model / too little history."""
    if len(history) < MIN_HISTORY:
        return None
    bundle = load_model(model_path)
    if bundle is None:
        return None
    import pandas as pd

    row = make_features(history, next_difficulty)
    frame = pd.DataFrame([row], columns=bundle["features"])
    return float(bundle["model"].predict_proba(frame)[0, 1])
