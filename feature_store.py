"""Builds attempt histories from the database (needs an app context)."""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from ml_features import frame_from_histories
from models import Attempt, Question, User, db


def _group(rows) -> Dict[Tuple[int, str], List[Dict[str, Any]]]:
    histories: Dict[Tuple[int, str], List[Dict[str, Any]]] = {}
    solved = set()
    for attempt, topic, question_difficulty in rows:
        counts = (attempt.user_id, attempt.question_id) not in solved
        histories.setdefault((attempt.user_id, topic), []).append(
            {
                "correct": bool(attempt.correct),
                "first_try": bool(attempt.first_try) if attempt.first_try is not None else True,
                "time_taken": float(attempt.time_taken or 0.0),
                "hints_used": int(attempt.hints_used or 0),
                "error_type": attempt.error_type or "none",
                "difficulty": attempt.difficulty or question_difficulty,
                "counts_for_mastery": counts,
            }
        )
        if attempt.correct:
            solved.add((attempt.user_id, attempt.question_id))
    return histories


def _base_query():
    return (
        db.session.query(Attempt, Question.topic, Question.difficulty)
        .join(Question, Question.id == Attempt.question_id)
        .join(User, User.id == Attempt.user_id)
        .filter(User.role == "student")
    )


def load_histories() -> Dict[Tuple[int, str], List[Dict[str, Any]]]:
    rows = _base_query().order_by(Attempt.user_id, Attempt.created_at, Attempt.id).all()
    return _group(rows)


def load_user_topic_history(user_id: int, topic: str) -> List[Dict[str, Any]]:
    rows = (
        _base_query()
        .filter(Attempt.user_id == user_id, Question.topic == topic)
        .order_by(Attempt.created_at, Attempt.id)
        .all()
    )
    return _group(rows).get((user_id, topic), [])


def export_training_csv(path: str = "data/real_features.csv") -> int:
    from pathlib import Path

    frame = frame_from_histories(load_histories())
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
    return len(frame)
