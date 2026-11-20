import pytest

pytest.importorskip("sklearn")
pytest.importorskip("xgboost")

from generate_synthetic_data import build_synthetic_dataset
from ml_predict import predict_next_correct
from ml_train import train_best_model


def test_train_and_predict(tmp_path):
    csv_path = tmp_path / "features.csv"
    model_path = tmp_path / "model.pkl"
    rows = build_synthetic_dataset(str(csv_path), n_students=30)
    assert rows > 500

    report = train_best_model(str(csv_path), str(model_path), str(tmp_path / "report.json"))
    assert report["best_model"] in report["models"]
    # sanity: the task is learnable but not trivially perfect (no label leakage)
    assert 0.55 < report["models"][report["best_model"]]["roc_auc"] < 0.97

    history = [
        {"correct": True, "first_try": True, "time_taken": 40, "hints_used": 0, "error_type": "none", "difficulty": 2},
        {"correct": True, "first_try": True, "time_taken": 50, "hints_used": 0, "error_type": "none", "difficulty": 3},
        {"correct": False, "first_try": True, "time_taken": 80, "hints_used": 1, "error_type": "logic", "difficulty": 3},
    ]
    p = predict_next_correct(history, 3, model_path=str(model_path))
    assert 0.0 <= p <= 1.0
    assert predict_next_correct(history[:1], 3, model_path=str(model_path)) is None
    assert predict_next_correct(history, 3, model_path=str(tmp_path / "missing.pkl")) is None
