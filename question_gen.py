from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv

try:
    import anthropic
except Exception:  # pragma: no cover - optional package
    anthropic = None

load_dotenv()

DEFAULT_MODEL = "claude-sonnet-5-5"
REQUIRED_KEYS = ["text", "difficulty", "starter_code", "tests", "reference_solution", "concept_question", "concept_answer"]


def strip_markdown_fences(payload: str) -> str:
    return re.sub(r"^```(?:json)?\s*|\s*```$", "", payload.strip(), flags=re.IGNORECASE | re.MULTILINE)


def _load_json(raw: str) -> Dict[str, Any]:
    text = strip_markdown_fences(raw)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise
        return json.loads(text[start : end + 1])


def parse_question_payload(raw: str) -> Dict[str, Any]:
    data = _load_json(raw)
    missing = [key for key in REQUIRED_KEYS if key not in data]
    if missing:
        raise ValueError(f"Question payload missing keys: {missing}")

    tests = data["tests"]
    if isinstance(tests, str):
        tests = tests.splitlines()
    data["tests"] = [str(t).strip() for t in tests if str(t).strip()][:5]
    try:
        data["difficulty"] = max(1, min(5, int(data["difficulty"])))
    except (TypeError, ValueError):
        data["difficulty"] = 3
    for key in ("text", "starter_code", "reference_solution", "concept_question", "concept_answer"):
        data[key] = str(data[key])
    return data


def generate_question(topic: str, difficulty: Optional[int] = None, model_name: Optional[str] = None) -> Dict[str, Any]:
    if anthropic is None:
        raise RuntimeError("The anthropic package is not installed.")
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise RuntimeError("ANTHROPIC_API_KEY is not set.")
    model_name = model_name or os.getenv("ANTHROPIC_MODEL", DEFAULT_MODEL)
    level = f" Difficulty must be {int(difficulty)} on a 1-5 scale." if difficulty else ""
    system = (
        "You write beginner-friendly Python coding exercises. Respond with ONLY a JSON object, "
        "no markdown fences, with keys: text, difficulty (integer 1-5), starter_code, tests, "
        "reference_solution, concept_question, concept_answer. "
        "tests is a list of 3 to 5 single-line `assert` statements that call the function from starter_code. "
        "reference_solution must be a complete, correct implementation using only the standard library "
        "(no input(), files or network)."
    )
    client = anthropic.Anthropic(timeout=60)
    response = client.messages.create(
        model=model_name,
        max_tokens=2000,
        system=system,
        messages=[{"role": "user", "content": f"Topic: {topic}.{level}"}],
    )
    content = "".join(b.text for b in response.content if getattr(b, "type", "") == "text")
    return parse_question_payload(content)


def verify_question(question: Dict[str, Any]) -> bool:
    from code_runner import run_code

    tests = question.get("tests") or []
    if isinstance(tests, str):
        tests = tests.splitlines()
    tests = [t.strip() for t in tests if t.strip()]
    reference_solution = question.get("reference_solution", "")
    if not tests or not reference_solution.strip():
        return False
    if not all(t.startswith("assert ") for t in tests):
        return False
    return all(run_code(reference_solution, t)["passed"] for t in tests)


def generate_verified_question(topic: str, difficulty: Optional[int] = None, attempts: int = 3) -> Dict[str, Any]:
    """Generate a question and only return it if its own reference solution passes every test."""
    last_error: Optional[Exception] = None
    for _ in range(attempts):
        try:
            question = generate_question(topic, difficulty)
        except (ValueError, json.JSONDecodeError) as exc:
            last_error = exc
            continue
        if verify_question(question):
            question["topic"] = topic
            return question
    raise ValueError(f"Could not produce a verified question after {attempts} tries ({last_error}).")
