from types import SimpleNamespace

from learner import (
    bkt_predict_correct, bkt_update, level_from_mastery, recommend_question, target_difficulty,
)


def q(id, topic, difficulty):
    return SimpleNamespace(id=id, topic=topic, difficulty=difficulty)


def test_bkt_correct_raises_and_incorrect_lowers_before_learning():
    assert bkt_update(0.3, True) > 0.3
    assert bkt_update(0.8, False) < 0.8 + 0.15  # a miss cannot beat a hit
    assert bkt_update(0.5, True) > bkt_update(0.5, False)


def test_bkt_stays_in_bounds():
    p = 0.3
    for _ in range(50):
        p = bkt_update(p, True)
    assert 0 < p <= 1


def test_predict_correct_range():
    assert 0.2 <= bkt_predict_correct(0.0) <= bkt_predict_correct(1.0) <= 0.9


def test_levels():
    assert level_from_mastery(0.2) == "Beginner"
    assert level_from_mastery(0.5) == "Intermediate"
    assert level_from_mastery(0.9) == "Advanced"


def test_target_difficulty_mapping():
    assert target_difficulty(0.0) == 1
    assert target_difficulty(0.5) == 3
    assert target_difficulty(1.0) == 5


def test_recommend_weakest_topic_and_matching_difficulty():
    questions = [q(1, "loops", 1), q(2, "loops", 5), q(3, "strings", 1), q(4, "strings", 3), q(5, "strings", 5)]
    chosen, info = recommend_question(questions, {"loops": 0.9, "strings": 0.5}, set())
    assert info["topic"] == "strings"
    assert chosen.id == 4  # difficulty 3 matches 50% mastery


def test_recommend_skips_solved_then_reviews():
    questions = [q(1, "loops", 2), q(2, "loops", 3)]
    chosen, _ = recommend_question(questions, {"loops": 0.3}, {1})
    assert chosen.id == 2
    chosen, info = recommend_question(questions, {"loops": 0.3}, {1, 2})
    assert info["review"] is True


def test_recommend_no_questions():
    assert recommend_question([], {}, set()) == (None, {})
