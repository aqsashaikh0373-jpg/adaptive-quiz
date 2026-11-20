"""Simulated students for developing/testing the ML pipeline before real data exists.

Each student has a latent skill that grows with practice. Correctness is drawn from
skill vs question difficulty; the training label (next attempt correct) is NOT a
function of any feature, so models can't score perfectly by cheating.
"""
from __future__ import annotations

import math
import random
from pathlib import Path

from ml_features import frame_from_histories

TOPICS = ["loops", "strings", "lists", "functions", "conditionals"]


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def simulate_histories(n_students: int = 60, seed: int = 42):
    rng = random.Random(seed)
    histories = {}
    for student_id in range(1, n_students + 1):
        for topic in TOPICS:
            skill = rng.gauss(-0.3, 1.0)
            learn_rate = rng.uniform(0.03, 0.15)
            history, last = [], None
            for _ in range(rng.randint(8, 16)):
                if last and not last["correct"] and rng.random() < 0.4:
                    difficulty, first_try = last["difficulty"], False
                else:
                    target = round(1 + 4 * _sigmoid(skill))
                    difficulty = max(1, min(5, target + rng.choice([-1, 0, 0, 1])))
                    first_try = True
                logit = 1.3 * (skill - 0.9 * (difficulty - 3)) + (0.5 if not first_try else 0.0)
                correct = rng.random() < _sigmoid(logit)
                hints = rng.randint(1, 2) if rng.random() < 0.2 + 0.4 * (1 - _sigmoid(skill)) else 0
                time_taken = max(10.0, rng.gauss(60 + 20 * (difficulty - 3) - 10 * skill, 15))
                if correct:
                    error_type = "none"
                else:
                    error_type = rng.choices(
                        ["syntax", "logic", "timeout", "name", "runtime"], [0.25, 0.5, 0.1, 0.1, 0.05]
                    )[0]
                last = {
                    "correct": correct,
                    "first_try": first_try,
                    "time_taken": round(time_taken, 1),
                    "hints_used": hints,
                    "error_type": error_type,
                    "difficulty": difficulty,
                    "counts_for_mastery": True,
                }
                history.append(last)
                skill += learn_rate * (1.0 if correct else 0.3)
            histories[(student_id, topic)] = history
    return histories


def build_synthetic_dataset(path: str = "data/features.csv", n_students: int = 60, seed: int = 42) -> int:
    frame = frame_from_histories(simulate_histories(n_students, seed))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
    return len(frame)


if __name__ == "__main__":
    print(f"Wrote {build_synthetic_dataset()} rows to data/features.csv")
