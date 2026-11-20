"""Upgrade an existing adaptive_quiz.db to the new schema. Run ONCE, before starting the app:

    python migrate_db.py
"""
import os
import shutil
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.abspath(os.getenv("ADAPTIVE_QUIZ_DB", os.path.join(BASE_DIR, "adaptive_quiz.db")))

ADDITIONS = {
    "attempt": [
        ("attempt_number", "INTEGER DEFAULT 1"),
        ("first_try", "BOOLEAN DEFAULT 1"),
        ("difficulty", "INTEGER DEFAULT 0"),
    ],
    "stats": [("correct_streak", "INTEGER DEFAULT 0")],
}


def columns(cur, table):
    return {row[1] for row in cur.execute(f"PRAGMA table_info({table})")}


def migrate(db_path: str = DB_PATH) -> None:
    if not os.path.exists(db_path):
        print(f"No database at {db_path}; nothing to migrate (the app will create a fresh one).")
        return
    shutil.copy(db_path, db_path + ".bak")
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    added = set()
    for table, cols in ADDITIONS.items():
        existing = columns(cur, table)
        if not existing:
            continue
        for name, ddl in cols:
            if name not in existing:
                cur.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
                added.add(name)
                print(f"Added {table}.{name}")

    if "correct_streak" in added:
        cur.execute("UPDATE stats SET correct_streak = streak")  # old streak meant correct-in-a-row
    if "attempt_number" in added:
        cur.execute(
            "UPDATE attempt SET difficulty = COALESCE((SELECT difficulty FROM question "
            "WHERE question.id = attempt.question_id), 0)"
        )
        counts = {}
        for attempt_id, user_id, question_id in cur.execute(
            "SELECT id, user_id, question_id FROM attempt ORDER BY created_at, id"
        ).fetchall():
            n = counts.get((user_id, question_id), 0) + 1
            counts[(user_id, question_id)] = n
            cur.execute(
                "UPDATE attempt SET attempt_number = ?, first_try = ? WHERE id = ?",
                (n, 1 if n == 1 else 0, attempt_id),
            )
        print("Backfilled attempt_number / first_try / difficulty")
    con.commit()
    con.close()
    print(f"Done. Backup saved to {db_path}.bak")


if __name__ == "__main__":
    migrate()
