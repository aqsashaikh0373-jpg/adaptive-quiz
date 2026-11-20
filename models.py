from __future__ import annotations

from datetime import datetime

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash


db = SQLAlchemy()


class User(db.Model, UserMixin):
    __tablename__ = "user"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="student")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)


class Question(db.Model):
    __tablename__ = "question"

    id = db.Column(db.Integer, primary_key=True)
    topic = db.Column(db.String(80), nullable=False)
    difficulty = db.Column(db.Integer, nullable=False)
    text = db.Column(db.Text, nullable=False)
    starter_code = db.Column(db.Text, default="")
    tests = db.Column(db.Text, default="")
    reference_solution = db.Column(db.Text, default="")
    concept_question = db.Column(db.Text, default="")
    concept_answer = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Attempt(db.Model):
    __tablename__ = "attempt"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("question.id"), nullable=False)
    correct = db.Column(db.Boolean, default=False)
    tests_passed = db.Column(db.Integer, default=0)
    time_taken = db.Column(db.Float, default=0.0)
    hints_used = db.Column(db.Integer, default=0)
    error_type = db.Column(db.String(50), default="none")
    # NEW: logged so ML features can be computed from real data
    attempt_number = db.Column(db.Integer, default=1)
    first_try = db.Column(db.Boolean, default=True)
    difficulty = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Mastery(db.Model):
    __tablename__ = "mastery"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    topic = db.Column(db.String(80), nullable=False)
    p_know = db.Column(db.Float, default=0.3)
    predicted_level = db.Column(db.String(20), default="Beginner")
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class MasteryHistory(db.Model):
    """One row per mastery update, used for progress charts."""

    __tablename__ = "mastery_history"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    topic = db.Column(db.String(80), nullable=False)
    p_know = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class HintLog(db.Model):
    __tablename__ = "hint_log"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("question.id"), nullable=False)
    level = db.Column(db.Integer, nullable=False)
    source = db.Column(db.String(20), default="ai")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Stats(db.Model):
    __tablename__ = "stats"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    points = db.Column(db.Integer, default=0)
    streak = db.Column(db.Integer, default=0)  # consecutive ACTIVE DAYS
    correct_streak = db.Column(db.Integer, default=0)  # consecutive correct answers
    last_active_date = db.Column(db.DateTime, default=datetime.utcnow)


def init_db(app) -> None:
    db.init_app(app)
    with app.app_context():
        db.create_all()
