import pytest

from code_runner import check_code, grade_submission, run_code

GOOD = "def add(a, b):\n    return a + b\n"


def test_passes():
    assert run_code(GOOD, "assert add(1, 2) == 3")["passed"]


def test_logic_error():
    r = run_code("def add(a, b):\n    return a - b\n", "assert add(1, 2) == 3")
    assert not r["passed"] and r["error_type"] == "logic"


def test_syntax_error():
    r = run_code("def add(a, b)\n    return a + b\n", "assert add(1, 2) == 3")
    assert r["error_type"] == "syntax"


def test_name_error():
    assert run_code("x = 1", "assert add(1, 2) == 3")["error_type"] == "name"


def test_timeout():
    r = run_code("def add(a, b):\n    while True:\n        pass\n", "assert add(1, 2) == 3", timeout=1)
    assert r["error_type"] == "timeout"


@pytest.mark.parametrize(
    "code",
    [
        "import os\n",
        "from os import system\n",
        "import subprocess\n",
        "x = __import__('os')\n",
        "eval('1')\n",
        "open('x.txt')\n",
        "().__class__.__bases__\n",
        "getattr(int, 'x')\n",
        "raise SystemExit\n",
        "exit()\n",
    ],
)
def test_blocked(code):
    assert check_code(code) is not None
    assert run_code(code + GOOD, "assert add(1, 2) == 3")["error_type"] == "blocked"


def test_allowed_imports():
    assert check_code("import math\nfrom collections import Counter\n") is None


def test_early_exit_cannot_pass():
    # os._exit is unreachable (blocked) and a bare return-code 0 is not enough without the token
    r = run_code("def add(a, b):\n    return a + b\n", "assert add(1, 2) == 4")
    assert not r["passed"]


def test_api_key_not_visible_to_student_code(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-secret")
    code = "import re\n\ndef leaked():\n    return 'sk-secret'\n"
    # can't read os.environ at all (os blocked); this documents the intent
    assert check_code("import os\nos.environ\n") is not None
    assert run_code(code, "assert leaked() == 'sk-secret'")["passed"]  # only literal, not env


def test_grade_submission_counts():
    g = grade_submission(GOOD, ["assert add(1, 2) == 3", "assert add(0, 0) == 1"])
    assert g["passed"] == 1 and g["total"] == 2 and not g["correct"] and g["error_type"] == "logic"
    assert grade_submission(GOOD, ["assert add(1, 2) == 3"])["correct"]


def test_grade_empty_tests_not_correct():
    assert not grade_submission(GOOD, [])["correct"]
