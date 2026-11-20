from __future__ import annotations

from statistics import mean
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple


def bkt_update(p: float, correct: bool, slip: float = 0.1, guess: float = 0.2, learn: float = 0.15) -> float:
    if correct:
        post = p * (1 - slip) / (p * (1 - slip) + (1 - p) * guess)
    else:
        post = p * slip / (p * slip + (1 - p) * (1 - guess))
    return post + (1 - post) * learn


def bkt_predict_correct(p: float, slip: float = 0.1, guess: float = 0.2) -> float:
    """BKT's probability that the NEXT attempt is correct (baseline for the ML model)."""
    return p * (1 - slip) + (1 - p) * guess


def level_from_mastery(p_know: float) -> str:
    if p_know < 0.4:
        return "Beginner"
    if p_know <= 0.7:
        return "Intermediate"
    return "Advanced"


def target_difficulty(p_know: float) -> int:
    """Map mastery (0-1) to a difficulty (1-5): 0.3 -> 2, 0.5 -> 3, 0.7 -> 4, 0.9 -> 5."""
    return max(1, min(5, round(1 + 4 * p_know)))


def recommend_question(
    questions: Iterable[Any],
    mastery_by_topic: Dict[str, float],
    solved_ids: Set[int],
    default_p: float = 0.3,
) -> Tuple[Optional[Any], Dict[str, Any]]:
    """Pick the weakest topic that still has unsolved questions, then the unsolved
    question whose difficulty is closest to the student's mastery level."""
    by_topic: Dict[str, list] = {}
    for q in questions:
        by_topic.setdefault(q.topic, []).append(q)
    if not by_topic:
        return None, {}

    def p_of(topic: str) -> float:
        return mastery_by_topic.get(topic, default_p)

    topics = sorted(by_topic, key=lambda t: (p_of(t), t))
    open_topics = [t for t in topics if any(q.id not in solved_ids for q in by_topic[t])]
    topic = (open_topics or topics)[0]
    p = p_of(topic)
    target = target_difficulty(p)
    unsolved = [q for q in by_topic[topic] if q.id not in solved_ids]
    review = not unsolved
    pool = unsolved or by_topic[topic]
    chosen = min(pool, key=lambda q: (abs(q.difficulty - target), q.difficulty, q.id))
    reason = f"Your mastery in {topic} is {p:.0%}, so a difficulty-{target} question fits best."
    if review:
        reason = f"You've solved everything in {topic} ({p:.0%} mastery) - here's one to review."
    return chosen, {"topic": topic, "p_know": p, "target_difficulty": target, "review": review, "reason": reason}


def build_feature_row(student_id: Any, topic: str, attempts: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not attempts:
        return {
            "student_id": student_id,
            "topic": topic,
            "attempts": 0,
            "accuracy": 0.0,
            "first_try_rate": 0.0,
            "avg_time": 0.0,
            "avg_hints": 0.0,
            "syntax_error_rate": 0.0,
            "logic_error_rate": 0.0,
            "timeout_rate": 0.0,
            "avg_difficulty": 0.0,
        }

    accuracy = mean(1.0 if a.get("correct") else 0.0 for a in attempts)
    first_try_rate = mean(1.0 if a.get("first_try", False) else 0.0 for a in attempts)
    avg_time = mean(float(a.get("time_taken", 0.0)) for a in attempts)
    avg_hints = mean(float(a.get("hints_used", 0)) for a in attempts)
    syntax_error_rate = mean(1.0 if a.get("error_type") == "syntax" else 0.0 for a in attempts)
    logic_error_rate = mean(1.0 if a.get("error_type") == "logic" else 0.0 for a in attempts)
    timeout_rate = mean(1.0 if a.get("error_type") == "timeout" else 0.0 for a in attempts)
    avg_difficulty = mean(float(a.get("difficulty", 0)) for a in attempts)

    return {
        "student_id": student_id,
        "topic": topic,
        "attempts": len(attempts),
        "accuracy": round(accuracy, 4),
        "first_try_rate": round(first_try_rate, 4),
        "avg_time": round(avg_time, 4),
        "avg_hints": round(avg_hints, 4),
        "syntax_error_rate": round(syntax_error_rate, 4),
        "logic_error_rate": round(logic_error_rate, 4),
        "timeout_rate": round(timeout_rate, 4),
        "avg_difficulty": round(avg_difficulty, 4),
    }
