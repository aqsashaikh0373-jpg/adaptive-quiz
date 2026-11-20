import pytest

from app import app
from models import Attempt, Mastery, MasteryHistory, Stats, User, db

CORRECT = "def reverse_string(s):\n    return s[::-1]\n"
WRONG = "def reverse_string(s):\n    return s\n"


@pytest.fixture()
def client():
    app.config["TESTING"] = True
    with app.app_context():
        db.drop_all()
        db.create_all()
    c = app.test_client()
    c.get("/seed")
    return c


def register(client, name="alice"):
    return client.post("/register", data={"username": name, "password": "password123"})


def test_student_cannot_open_teacher_pages(client):
    register(client)
    assert client.get("/teacher").status_code == 403
    assert client.get("/teacher/analytics").status_code == 403
    assert client.post("/teacher/questions/generate", json={"topic": "x"}).status_code == 403


def test_attempt_logging_and_scoring(client):
    register(client)
    client.get("/question/1")
    client.post("/question/1", data={"student_code": WRONG})
    client.get("/question/1")
    client.post("/question/1", data={"student_code": CORRECT})
    with app.app_context():
        attempts = Attempt.query.order_by(Attempt.id).all()
        assert [a.attempt_number for a in attempts] == [1, 2]
        assert [a.first_try for a in attempts] == [True, False]
        assert attempts[0].difficulty == 2 and attempts[1].correct is True
        stats = Stats.query.filter_by(user_id=attempts[0].user_id).first()
        assert stats.points == 2 + 10
        assert stats.streak == 1
        assert MasteryHistory.query.count() == 2


def test_resolving_does_not_farm_points_or_mastery(client):
    register(client)
    client.get("/question/1")
    client.post("/question/1", data={"student_code": CORRECT})
    with app.app_context():
        p_before = Mastery.query.first().p_know
        points_before = Stats.query.filter(Stats.points > 0).first().points
    client.get("/question/1")
    client.post("/question/1", data={"student_code": CORRECT})
    with app.app_context():
        assert Mastery.query.first().p_know == p_before
        assert Stats.query.filter(Stats.points > 0).first().points == points_before
        assert Attempt.query.count() == 2


def test_blocked_code_is_marked_incorrect(client):
    register(client)
    client.get("/question/1")
    client.post("/question/1", data={"student_code": "import os\n" + CORRECT})
    with app.app_context():
        a = Attempt.query.first()
        assert a.correct is False and a.error_type == "blocked"


def test_hints_are_limited_and_recorded(client):
    register(client)
    client.get("/question/1")
    r1 = client.post("/question/1/hint", json={"student_code": ""})
    r2 = client.post("/question/1/hint", json={"student_code": ""})
    r3 = client.post("/question/1/hint", json={"student_code": ""})
    assert r1.status_code == 200 and r1.get_json()["level"] == 1 and r1.get_json()["source"] == "fallback"
    assert r2.get_json()["remaining"] == 0
    assert r3.status_code == 429
    client.post("/question/1", data={"student_code": CORRECT})
    with app.app_context():
        a = Attempt.query.first()
        assert a.hints_used == 2
        assert Stats.query.filter(Stats.points > 0).first().points == 6  # 10 - 2*2


def test_dashboard_and_progress_render(client):
    register(client)
    client.get("/question/1")
    client.post("/question/1", data={"student_code": CORRECT})
    assert client.get("/dashboard").status_code == 200
    assert client.get("/progress").status_code == 200


def test_teacher_analytics_renders(client):
    client.post("/login", data={"username": "teacher", "password": "teacher123"})
    assert client.get("/teacher/analytics").status_code == 200
    r = client.post("/teacher/questions/generate", json={"topic": "loops"})
    assert r.status_code == 503  # no API key configured
