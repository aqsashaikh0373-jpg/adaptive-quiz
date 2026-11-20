from __future__ import annotations

from datetime import datetime, timedelta

SOLVE_POINTS = 10
MIN_SOLVE_POINTS = 5
HINT_PENALTY = 2
PARTICIPATION_POINTS = 2


def award_points(
    stats,
    is_correct: bool,
    already_solved: bool = False,
    hints_used: int = 0,
    attempt_number: int = 1,
) -> int:
    """Award points without allowing farming.

    - First correct solve: 10 points, minus 2 per hint (minimum 5).
    - Re-solving an already solved question: 0 points.
    - Wrong answer: 2 participation points on the first attempt only.
    """
    if is_correct:
        points = 0 if already_solved else max(MIN_SOLVE_POINTS, SOLVE_POINTS - HINT_PENALTY * hints_used)
    else:
        points = PARTICIPATION_POINTS if (attempt_number == 1 and not already_solved) else 0

    stats.points = (stats.points or 0) + points
    if is_correct:
        if not already_solved:
            stats.correct_streak = (stats.correct_streak or 0) + 1
    else:
        stats.correct_streak = 0
    return points


def update_daily_streak(stats, now: datetime | None = None) -> int:
    """Streak counts consecutive days with at least one attempt."""
    now = now or datetime.utcnow()
    today = now.date()
    last = stats.last_active_date.date() if stats.last_active_date else None
    current = stats.streak or 0
    if last == today:
        stats.streak = max(current, 1)
    elif last == today - timedelta(days=1):
        stats.streak = current + 1
    else:
        stats.streak = 1
    stats.last_active_date = now
    return stats.streak
