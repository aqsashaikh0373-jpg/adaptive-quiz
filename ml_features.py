"""Shared feature logic for the ML pipeline.

Task: predict whether a student's NEXT attempt in a topic is correct, using only
their history BEFORE that attempt. The label is never derived from a feature, so
there is no leakage. BKT's own prediction is kept as a baseline column (bkt_p).
"""
from __future__ import annotations

from statistics import mean
from typing import Any, Dict, List, Tuple

from learner import bkt_predict_correct, bkt_update, build_feature_row

FEATURES = [
    "attempts",
    "accuracy",
    "recent_accuracy",
    "first_try_rate",
    "avg_time",
    "avg_hints",
    "syntax_error_rate",
    "logic_error_rate",
    "timeout_rate",
    "avg_difficulty",
    "next_difficulty",
]
MIN_HISTORY = 2


def make_features(history: List[Dict[str, Any]], next_difficulty: float) -> Dict[str, float]:
    row = build_feature_row(None, "", history)
    recent = history[-3:]
    row["recent_accuracy"] = mean(1.0 if a.get("correct") else 0.0 for a in recent) if recent else 0.0
    row["next_difficulty"] = float(next_difficulty)
    return {name: row[name] for name in FEATURES}


def frame_from_histories(histories: Dict[Tuple[Any, str], List[Dict[str, Any]]]):
    """histories: {(student_id, topic): [attempt dicts in time order]} -> training DataFrame."""
    import pandas as pd

    rows = []
    for (student_id, topic), attempts in histories.items():
        p = 0.3
        for i, attempt in enumerate(attempts):
            correct = bool(attempt.get("correct"))
            if i >= MIN_HISTORY:
                feats = make_features(attempts[:i], attempt.get("difficulty", 0))
                rows.append(
                    {
                        "student_id": student_id,
                        "topic": topic,
                        "attempt_index": i,
                        "bkt_p": round(bkt_predict_correct(p), 4),
                        **feats,
                        "target": int(correct),
                    }
                )
            if attempt.get("counts_for_mastery", True):
                p = bkt_update(p, correct)
    return pd.DataFrame(rows)
