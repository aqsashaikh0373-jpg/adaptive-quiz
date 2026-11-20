from datetime import datetime, timedelta
from types import SimpleNamespace

from gamification import award_points, update_daily_streak


def stats(**kw):
    base = dict(points=0, streak=0, correct_streak=0, last_active_date=datetime.utcnow())
    base.update(kw)
    return SimpleNamespace(**base)


def test_first_solve_full_points():
    s = stats()
    assert award_points(s, True) == 10
    assert s.correct_streak == 1


def test_hints_reduce_points_with_floor():
    assert award_points(stats(), True, hints_used=1) == 8
    assert award_points(stats(), True, hints_used=10) == 5


def test_resolving_gives_nothing():
    s = stats(correct_streak=2)
    assert award_points(s, True, already_solved=True) == 0
    assert s.correct_streak == 2


def test_wrong_answer_participation_only_first_try():
    assert award_points(stats(), False, attempt_number=1) == 2
    assert award_points(stats(), False, attempt_number=2) == 0


def test_wrong_resets_correct_streak():
    s = stats(correct_streak=3)
    award_points(s, False)
    assert s.correct_streak == 0


def test_daily_streak():
    now = datetime(2026, 1, 10, 12)
    s = stats(streak=3, last_active_date=now - timedelta(days=1))
    assert update_daily_streak(s, now) == 4
    assert update_daily_streak(s, now) == 4  # same day: unchanged
    s = stats(streak=5, last_active_date=now - timedelta(days=3))
    assert update_daily_streak(s, now) == 1
