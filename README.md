# Adaptive Quiz

A local adaptive Python quiz app: BKT mastery tracking, AI hints, difficulty-matched recommendations,
an ML model compared against BKT, and teacher analytics.

## Run locally

```bash
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
python -m pip install -r requirements.txt
copy .env.example .env         # then edit SECRET_KEY (and ANTHROPIC_API_KEY for AI features)
python migrate_db.py           # ONLY if you already have an adaptive_quiz.db from the old version
python app.py
```

Open `http://127.0.0.1:5000/seed` once to create `teacher` / `teacher123` and two sample questions.

## What's new
- **Hints**: students get up to 2 hints per attempt (AI, with a static fallback). Each hint costs 2 points and is logged in `attempt.hints_used`.
- **Real feature logging**: attempts store `attempt_number`, `first_try` and `difficulty`.
- **Adaptive selection**: weakest topic first, then the unsolved question closest to the student's mastery level.
- **Anti-farming**: re-solving a question gives 0 points and doesn't move mastery. `streak` is now consecutive active days; `correct_streak` is the answer streak.
- **AI question drafting**: "Generate with AI" on the new-question page; drafts are verified against their own reference solution, and re-verified on save.
- **Progress charts** (`/progress`) and a **teacher heatmap + model comparison** (`/teacher/analytics`).
- **Security**: CSRF protection, AST-based code check with an import allowlist, early-exit protection, API key hidden from the code runner, optional Docker sandbox.

## Wiring the new templates
Add these one-liners to your existing templates:
- `question.html`: `{% include "_hint_widget.html" %}` below the code editor (textarea named `student_code`).
- `new_question.html`: `{% include "_generate_widget.html" %}` near the top.
- `dashboard.html`: `{% include "_dashboard_extras.html" %}` where the recommendation is shown.
- `teacher.html`: add `<a href="{{ url_for('teacher_analytics') }}">Class analytics</a>`.

`progress.html` and `teacher_analytics.html` are standalone; change them to `{% extends "base.html" %}` if you have a base layout.

## ML pipeline: BKT vs ML
Task: predict whether a student's **next** attempt in a topic is correct, from their history only (no label leakage).

```bash
python generate_synthetic_data.py        # simulated students -> data/features.csv (to develop the pipeline)
python ml_train.py                       # trains LogisticRegression / RandomForest / XGBoost, grouped CV by student
# with real data (needs a few dozen attempts from several students):
python export_training_data.py           # -> data/real_features.csv
python ml_train.py data/real_features.csv
```
The report (`models_saved/report.json`) compares each model with the BKT baseline and appears on `/teacher/analytics`.
Results on synthetic data only show the pipeline works; claim nothing about real learners until you train on real attempts.

## Sandbox
`SANDBOX_MODE=local` runs code in a restricted subprocess (CPU/memory limits on Linux/macOS, no env secrets, import allowlist).
That is **not** a security boundary. For anything beyond localhost use `SANDBOX_MODE=docker` (needs Docker; pulls `python:3.12-slim`; no network, 128 MB RAM, 0.5 CPU, 64 pids, read-only FS).

## Tests
```bash
python -m pytest -q
```
