"""Train next-attempt-correct models and compare them against the BKT baseline.

    python ml_train.py [csv_path]
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Dict

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, f1_score, log_loss, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from ml_features import FEATURES

MODEL_FACTORIES = {
    "LogisticRegression": lambda: make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
    "RandomForest": lambda: RandomForestClassifier(n_estimators=200, min_samples_leaf=3, random_state=42),
    "XGBoost": lambda: XGBClassifier(
        n_estimators=150, max_depth=3, learning_rate=0.1, eval_metric="logloss", random_state=42
    ),
}


def evaluate(y, proba) -> Dict[str, Any]:
    y = np.asarray(y)
    proba = np.clip(np.asarray(proba, dtype=float), 1e-6, 1 - 1e-6)
    pred = proba >= 0.5
    out = {
        "accuracy": accuracy_score(y, pred),
        "f1": f1_score(y, pred, zero_division=0),
        "brier": brier_score_loss(y, proba),
        "log_loss": log_loss(y, proba, labels=[0, 1]),
        "roc_auc": roc_auc_score(y, proba) if len(set(y.tolist())) > 1 else float("nan"),
    }
    return {k: (None if math.isnan(v) else round(float(v), 4)) for k, v in out.items()}


def _out_of_fold(factory, X, y, groups, n_splits: int) -> np.ndarray:
    oof = np.zeros(len(y))
    for train_idx, test_idx in GroupKFold(n_splits=n_splits).split(X, y, groups):
        y_train = y.iloc[train_idx]
        if y_train.nunique() < 2:
            oof[test_idx] = float(y_train.mean())
            continue
        model = factory()
        model.fit(X.iloc[train_idx], y_train)
        oof[test_idx] = model.predict_proba(X.iloc[test_idx])[:, 1]
    return oof


def train_best_model(
    csv_path: str = "data/features.csv",
    model_path: str = "models_saved/best_model.pkl",
    report_path: str = "models_saved/report.json",
) -> Dict[str, Any]:
    df = pd.read_csv(csv_path)
    needed = {"student_id", "target", "bkt_p", *FEATURES}
    missing = needed - set(df.columns)
    if missing:
        raise ValueError(f"CSV is missing columns: {sorted(missing)}")
    if len(df) < 30 or df["student_id"].nunique() < 3:
        raise ValueError("Need at least 30 rows from 3+ students to train. Collect more attempts first.")

    X, y, groups = df[FEATURES], df["target"].astype(int), df["student_id"]
    n_splits = min(5, groups.nunique())

    results = {name: evaluate(y, _out_of_fold(f, X, y, groups, n_splits)) for name, f in MODEL_FACTORIES.items()}
    baseline = evaluate(y, df["bkt_p"])
    best_name = max(results, key=lambda n: results[n]["roc_auc"] or 0.0)

    final_model = MODEL_FACTORIES[best_name]()
    final_model.fit(X, y)
    Path(model_path).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": final_model, "features": FEATURES, "name": best_name}, model_path)

    report = {
        "best_model": best_name,
        "rows": int(len(df)),
        "students": int(groups.nunique()),
        "cv_folds": n_splits,
        "baseline_bkt": baseline,
        "models": results,
        "model_path": model_path,
    }
    Path(report_path).parent.mkdir(parents=True, exist_ok=True)
    Path(report_path).write_text(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "data/features.csv"
    rep = train_best_model(path)
    print(f"Rows: {rep['rows']}  Students: {rep['students']}  Best: {rep['best_model']}")
    print(f"{'model':20s} {'roc_auc':>8s} {'accuracy':>9s} {'f1':>6s} {'brier':>7s}")
    for name, m in {"BKT (baseline)": rep["baseline_bkt"], **rep["models"]}.items():
        print(f"{name:20s} {m['roc_auc']!s:>8} {m['accuracy']!s:>9} {m['f1']!s:>6} {m['brier']!s:>7}")
