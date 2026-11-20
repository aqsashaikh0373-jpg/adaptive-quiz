from __future__ import annotations

import json
import logging
import os
import secrets
import time
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, abort, flash, jsonify, redirect, render_template, request, session, url_for
from flask_login import LoginManager, current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash

from code_runner import grade_submission
from csrf import init_csrf
from gamification import award_points, update_daily_streak
from hints import MAX_HINTS, get_hint
from learner import bkt_predict_correct, bkt_update, level_from_mastery, recommend_question
from ml_predict import predict_next_correct
from models import Attempt, HintLog, Mastery, MasteryHistory, Question, Stats, User, db, init_db


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))
DB_PATH = os.path.abspath(os.getenv("ADAPTIVE_QUIZ_DB", os.path.join(BASE_DIR, "adaptive_quiz.db")))
REPORT_PATH = os.path.join(BASE_DIR, "models_saved", "report.json")

app = Flask(__name__)
_secret = os.getenv("SECRET_KEY")
if not _secret:
    logging.warning("SECRET_KEY is not set; using a random key (sessions reset on restart). Set it in .env.")
    _secret = secrets.token_hex(32)
app.config["SECRET_KEY"] = _secret
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{DB_PATH}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 128 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

init_db(app)
init_csrf(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"


@login_manager.user_loader
def load_user(user_id: str):
    return db.session.get(User, int(user_id))


def teacher_required() -> None:
    if current_user.role != "teacher":
        abort(403)


@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not username or not password:
            flash("Username and password are required.")
            return redirect(url_for("register"))
        if len(username) > 80 or len(password) < 8:
            flash("Use a username of at most 80 characters and a password of at least 8 characters.")
            return redirect(url_for("register"))
        if User.query.filter_by(username=username).first():
            flash("Username already exists.")
            return redirect(url_for("register"))
        user = User(username=username, role="student")
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
        db.session.add(Stats(user_id=user.id, points=0, streak=0, correct_streak=0, last_active_date=datetime.utcnow()))
        db.session.commit()
        login_user(user)
        return redirect(url_for("dashboard"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Invalid credentials.")
        return redirect(url_for("login"))
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


def _build_recommendation(mastery_by_topic, available_questions, solved_ids):
    question, info = recommend_question(available_questions, mastery_by_topic, solved_ids)
    if question is None:
        return None, None
    p_know = info["p_know"]
    info["bkt_p_correct"] = bkt_predict_correct(p_know)
    info["ml_p_correct"] = None
    try:
        from feature_store import load_user_topic_history

        history = load_user_topic_history(current_user.id, question.topic)
        info["ml_p_correct"] = predict_next_correct(history, question.difficulty)
    except Exception:  # a missing/old model must never break the dashboard
        logging.exception("ML prediction failed")
    return question, info


@app.route("/dashboard")
@login_required
def dashboard():
    mastery_rows = Mastery.query.filter_by(user_id=current_user.id).order_by(Mastery.topic).all()
    stats = Stats.query.filter_by(user_id=current_user.id).first()
    attempt_count = Attempt.query.filter_by(user_id=current_user.id).count()
    recent_attempts = (
        Attempt.query.filter_by(user_id=current_user.id).order_by(Attempt.created_at.desc()).limit(8).all()
    )
    recent_questions = (
        {
            q.id: q
            for q in Question.query.filter(Question.id.in_([a.question_id for a in recent_attempts])).all()
        }
        if recent_attempts
        else {}
    )
    available_questions = Question.query.order_by(Question.topic, Question.difficulty, Question.id).all()
    solved_ids = {
        row[0]
        for row in db.session.query(Attempt.question_id)
        .filter_by(user_id=current_user.id, correct=True)
        .distinct()
        .all()
    }
    mastery_by_topic = {row.topic: row.p_know for row in mastery_rows}
    recommended_question, recommendation = _build_recommendation(mastery_by_topic, available_questions, solved_ids)

    return render_template(
        "dashboard.html",
        user=current_user,
        mastery_rows=mastery_rows,
        stats=stats,
        attempt_count=attempt_count,
        recent_attempts=recent_attempts,
        recent_questions=recent_questions,
        recommended_question=recommended_question,
        recommendation=recommendation,
        solved_ids=solved_ids,
        available_questions=available_questions,
    )


@app.route("/progress")
@login_required
def progress():
    history = (
        MasteryHistory.query.filter_by(user_id=current_user.id).order_by(MasteryHistory.created_at, MasteryHistory.id).all()
    )
    series = {}
    for row in history:
        points = series.setdefault(row.topic, [])
        points.append({"x": len(points) + 1, "y": round(row.p_know, 3)})

    topic_stats = []
    rows = (
        db.session.query(Question.topic, Attempt.correct)
        .join(Question, Question.id == Attempt.question_id)
        .filter(Attempt.user_id == current_user.id)
        .all()
    )
    by_topic = {}
    for topic, correct in rows:
        by_topic.setdefault(topic, []).append(bool(correct))
    for topic, results in sorted(by_topic.items()):
        topic_stats.append({"topic": topic, "attempts": len(results), "accuracy": sum(results) / len(results)})
    return render_template("progress.html", series=series, topic_stats=topic_stats)


@app.route("/teacher")
@login_required
def teacher():
    teacher_required()
    student_count = User.query.filter_by(role="student").count()
    question_count = Question.query.count()
    students = User.query.filter_by(role="student").order_by(User.username).all()
    mastery_rows = (
        db.session.query(Mastery, User)
        .join(User, User.id == Mastery.user_id)
        .filter(User.role == "student")
        .order_by(User.username, Mastery.topic)
        .all()
    )
    recent_attempts = (
        db.session.query(Attempt, User, Question)
        .join(User, User.id == Attempt.user_id)
        .join(Question, Question.id == Attempt.question_id)
        .filter(User.role == "student")
        .order_by(Attempt.created_at.desc())
        .limit(12)
        .all()
    )
    return render_template(
        "teacher.html",
        student_count=student_count,
        question_count=question_count,
        students=students,
        mastery_rows=mastery_rows,
        recent_attempts=recent_attempts,
    )


@app.route("/teacher/analytics")
@login_required
def teacher_analytics():
    teacher_required()
    students = User.query.filter_by(role="student").order_by(User.username).all()
    topics = [row[0] for row in db.session.query(Question.topic).distinct().order_by(Question.topic).all()]
    matrix = {}
    for m in Mastery.query.all():
        matrix.setdefault(m.user_id, {})[m.topic] = m.p_know
    report = None
    if os.path.exists(REPORT_PATH):
        with open(REPORT_PATH, encoding="utf-8") as handle:
            report = json.load(handle)
    return render_template("teacher_analytics.html", students=students, topics=topics, matrix=matrix, report=report)


@app.route("/teacher/questions/new", methods=["GET", "POST"])
@login_required
def new_question():
    teacher_required()
    if request.method == "POST":
        topic = request.form.get("topic", "").strip()
        text = request.form.get("text", "").strip()
        starter_code = request.form.get("starter_code", "")
        tests = [line.strip() for line in request.form.get("tests", "").splitlines() if line.strip()]
        reference_solution = request.form.get("reference_solution", "")
        concept_question = request.form.get("concept_question", "").strip()
        concept_answer = request.form.get("concept_answer", "").strip()
        try:
            difficulty = int(request.form.get("difficulty", ""))
        except ValueError:
            difficulty = 0

        if not topic or len(topic) > 80 or not text or not reference_solution.strip():
            flash("Topic, question text, and reference solution are required.")
            return render_template("new_question.html")
        if not 1 <= difficulty <= 5:
            flash("Difficulty must be between 1 and 5.")
            return render_template("new_question.html")
        if not 1 <= len(tests) <= 5 or not all(test.startswith("assert ") for test in tests):
            flash("Add 1-5 tests, with one assert statement on each line.")
            return render_template("new_question.html")

        from question_gen import verify_question

        question_data = {
            "text": text,
            "difficulty": difficulty,
            "starter_code": starter_code,
            "tests": tests,
            "reference_solution": reference_solution,
            "concept_question": concept_question,
            "concept_answer": concept_answer,
        }
        if not verify_question(question_data):
            flash("The reference solution did not pass every test. Check the solution and tests.")
            return render_template("new_question.html")

        db.session.add(
            Question(
                topic=topic,
                difficulty=difficulty,
                text=text,
                starter_code=starter_code,
                tests="\n".join(tests),
                reference_solution=reference_solution,
                concept_question=concept_question,
                concept_answer=concept_answer,
            )
        )
        db.session.commit()
        flash("Verified question added.")
        return redirect(url_for("teacher"))
    return render_template("new_question.html")


@app.route("/teacher/questions/generate", methods=["POST"])
@login_required
def generate_question_route():
    """Returns an AI-drafted, already-verified question as JSON to prefill the form.
    Nothing is saved; the teacher reviews it and submits the normal form (which verifies again)."""
    teacher_required()
    payload = request.get_json(silent=True) or {}
    topic = str(payload.get("topic", "")).strip()
    if not topic or len(topic) > 80:
        return jsonify(error="Enter a topic (max 80 characters) first."), 400
    try:
        difficulty = int(payload.get("difficulty") or 0) or None
    except (TypeError, ValueError):
        difficulty = None

    from question_gen import generate_verified_question

    try:
        question = generate_verified_question(topic, difficulty)
    except RuntimeError as exc:
        return jsonify(error=str(exc)), 503
    except Exception:
        logging.exception("Question generation failed")
        return jsonify(error="Could not generate a verified question. Please try again."), 502
    question["tests"] = list(question["tests"])
    return jsonify(question)


@app.route("/question/<int:question_id>", methods=["GET", "POST"])
@login_required
def question_page(question_id: int):
    question = db.get_or_404(Question, question_id)
    if request.method == "POST":
        student_code = request.form.get("student_code", "")
        test_lines = [line.strip() for line in (question.tests or "").splitlines() if line.strip()]
        if not test_lines:
            flash("This question has no tests yet and cannot be graded.")
            return redirect(url_for("question_page", question_id=question.id))

        grade = grade_submission(student_code, test_lines)
        is_correct = grade["correct"]

        started_at = session.pop(f"question_started_{question.id}", None)
        time_taken = max(0.0, time.time() - started_at) if isinstance(started_at, (int, float)) else 0.0
        hints_used = int(session.pop(f"hints_{question.id}", 0))

        prior_attempts = Attempt.query.filter_by(user_id=current_user.id, question_id=question.id).count()
        already_solved = (
            db.session.query(Attempt.id)
            .filter_by(user_id=current_user.id, question_id=question.id, correct=True)
            .first()
            is not None
        )

        db.session.add(
            Attempt(
                user_id=current_user.id,
                question_id=question.id,
                correct=is_correct,
                tests_passed=grade["passed"],
                time_taken=round(time_taken, 2),
                hints_used=hints_used,
                error_type=grade["error_type"],
                attempt_number=prior_attempts + 1,
                first_try=prior_attempts == 0,
                difficulty=question.difficulty,
            )
        )

        # Re-practising a question you already solved must not inflate mastery.
        if not already_solved:
            mastery = Mastery.query.filter_by(user_id=current_user.id, topic=question.topic).first()
            if mastery is None:
                mastery = Mastery(user_id=current_user.id, topic=question.topic, p_know=0.3)
                db.session.add(mastery)
            mastery.p_know = bkt_update(mastery.p_know if mastery.p_know is not None else 0.3, is_correct)
            mastery.predicted_level = level_from_mastery(mastery.p_know)
            db.session.add(MasteryHistory(user_id=current_user.id, topic=question.topic, p_know=mastery.p_know))

        stats = Stats.query.filter_by(user_id=current_user.id).first()
        if stats is None:
            stats = Stats(user_id=current_user.id, points=0, streak=0, correct_streak=0, last_active_date=datetime.utcnow())
            db.session.add(stats)
        points_awarded = award_points(
            stats, is_correct, already_solved=already_solved, hints_used=hints_used, attempt_number=prior_attempts + 1
        )
        update_daily_streak(stats)

        db.session.commit()
        if is_correct:
            note = " (already solved, so no extra points)" if already_solved else ""
            flash(f"All {grade['passed']} tests passed! You earned {points_awarded} points{note}.")
        else:
            flash(f"{grade['passed']} of {grade['total']} tests passed. {grade['error'] or 'Review your solution and try again.'}")
        return redirect(url_for("dashboard"))

    session[f"question_started_{question.id}"] = time.time()
    session[f"hints_{question.id}"] = 0
    return render_template("question.html", question=question, max_hints=MAX_HINTS)


@app.route("/question/<int:question_id>/hint", methods=["POST"])
@login_required
def question_hint(question_id: int):
    question = db.get_or_404(Question, question_id)
    key = f"hints_{question.id}"
    used = int(session.get(key, 0))
    if used >= MAX_HINTS:
        return jsonify(error="You've used all the hints for this attempt.", remaining=0), 429
    payload = request.get_json(silent=True) or {}
    code = str(payload.get("student_code", ""))[:5000]
    level = used + 1
    result = get_hint(question, code, level)
    session[key] = level
    db.session.add(HintLog(user_id=current_user.id, question_id=question.id, level=level, source=result["source"]))
    db.session.commit()
    return jsonify(hint=result["hint"], level=level, remaining=MAX_HINTS - level, source=result["source"])


@app.route("/seed")
def seed_demo_data():
    if request.remote_addr not in {"127.0.0.1", "::1"}:
        abort(403)
    teacher = User.query.filter_by(username="teacher").first()
    if teacher is None:
        teacher = User(username="teacher", role="teacher")
        teacher.set_password("teacher123")
        db.session.add(teacher)
        db.session.flush()
        db.session.add(Stats(user_id=teacher.id, points=0, streak=0, correct_streak=0, last_active_date=datetime.utcnow()))
    sample_questions = [
        {
            "topic": "strings",
            "difficulty": 2,
            "text": "Write a function that reverses a string.",
            "starter_code": "def reverse_string(s):\n    pass\n",
            "tests": "assert reverse_string('abc') == 'cba'\nassert reverse_string('') == ''\nassert reverse_string('a') == 'a'",
            "reference_solution": "def reverse_string(s):\n    return s[::-1]\n",
            "concept_question": "How does slicing work in Python?",
            "concept_answer": "s[::-1] creates a reversed copy of the string.",
        },
        {
            "topic": "loops",
            "difficulty": 2,
            "text": "Write a function to sum the numbers in a list.",
            "starter_code": "def total(values):\n    pass\n",
            "tests": "assert total([1, 2, 3]) == 6\nassert total([]) == 0\nassert total([5]) == 5",
            "reference_solution": "def total(values):\n    return sum(values)\n",
            "concept_question": "What is an accumulator?",
            "concept_answer": "It is a variable that stores the running total while iterating.",
        },
    ]
    for payload in sample_questions:
        if not Question.query.filter_by(topic=payload["topic"], text=payload["text"]).first():
            db.session.add(Question(**payload))
    db.session.commit()
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG") == "1")
