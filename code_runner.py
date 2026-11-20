from __future__ import annotations

import ast
import os
import secrets
import subprocess
import sys
import tempfile
import uuid
from typing import Any, Dict, List, Optional

# NOT a perfect sandbox. For anything public-facing use SANDBOX_MODE=docker
# (no network, memory/CPU/pid limits, read-only filesystem).

ALLOWED_MODULES = {
    "math", "random", "itertools", "collections", "string", "re", "functools", "heapq",
    "bisect", "statistics", "datetime", "typing", "decimal", "fractions", "operator",
    "copy", "dataclasses", "enum", "textwrap",
}
BLOCKED_NAMES = {
    "eval", "exec", "compile", "open", "__import__", "breakpoint", "exit", "quit", "help",
    "globals", "locals", "vars", "getattr", "setattr", "delattr", "SystemExit",
    "__builtins__", "__loader__", "__spec__",
}
ALLOWED_DUNDER_ATTRS = {"__init__", "__name__", "__str__", "__repr__", "__len__", "__eq__"}

MAX_OUTPUT_CHARS = 2000
MEMORY_LIMIT_BYTES = 512 * 1024 * 1024


def check_code(code: str) -> Optional[str]:
    """Static check. Returns a reason string if the code must be blocked, else None.
    Syntax errors are not blocked here; the interpreter reports them to the student."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root not in ALLOWED_MODULES:
                    return f"import of '{root}' is not allowed"
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if node.level or root not in ALLOWED_MODULES:
                return f"import from '{root or '.'}' is not allowed"
        elif isinstance(node, ast.Name) and node.id in BLOCKED_NAMES:
            return f"'{node.id}' is not allowed"
        elif isinstance(node, ast.Attribute):
            attr = node.attr
            if attr.startswith("__") and attr.endswith("__") and attr not in ALLOWED_DUNDER_ATTRS:
                return f"access to '{attr}' is not allowed"
    return None


def _preexec(timeout: int):
    if os.name != "posix":
        return None
    try:
        import resource
    except ImportError:  # pragma: no cover
        return None

    def apply_limits() -> None:
        resource.setrlimit(resource.RLIMIT_CPU, (timeout + 1, timeout + 1))
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))

    return apply_limits


def _run_local(path: str, workdir: str, timeout: int) -> subprocess.CompletedProcess:
    # Minimal environment: the child must NOT inherit ANTHROPIC_API_KEY / SECRET_KEY.
    env = {"PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    if os.name == "nt":
        env["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", "")
    return subprocess.run(
        [sys.executable, "-I", path],
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
        cwd=workdir,
        stdin=subprocess.DEVNULL,
        preexec_fn=_preexec(timeout),
    )


def _run_docker(path: str, timeout: int) -> subprocess.CompletedProcess:
    name = f"quiz-{uuid.uuid4().hex[:12]}"
    image = os.getenv("SANDBOX_IMAGE", "python:3.12-slim")
    cmd = [
        "docker", "run", "--rm", "--name", name,
        "--network", "none", "--memory", "128m", "--cpus", "0.5", "--pids-limit", "64",
        "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "-v", f"{path}:/sandbox/run.py:ro",
        image, "python", "-I", "/sandbox/run.py",
    ]
    startup = int(os.getenv("SANDBOX_STARTUP_SECONDS", "7"))
    try:
        return subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout + startup, stdin=subprocess.DEVNULL
        )
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "kill", name], capture_output=True)
        raise


def run_code(student_code: str, test_code: str, timeout: int = 3) -> Dict[str, Any]:
    if not student_code or not test_code:
        return {"passed": False, "error_type": "empty", "error": "Missing code", "output": ""}
    problem = check_code(student_code)
    if problem:
        return {"passed": False, "error_type": "blocked", "error": f"Blocked code: {problem}", "output": ""}

    # The tests only count if this random token is printed AFTER they run, so
    # a student can't pass by exiting early.
    token = secrets.token_hex(16)
    program = f"{student_code}\n\n{test_code}\nprint({token!r})\n"

    workdir = tempfile.mkdtemp(prefix="quiz_")
    path = os.path.join(workdir, "solution.py")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(program)
    os.chmod(workdir, 0o755)
    os.chmod(path, 0o644)

    try:
        if os.getenv("SANDBOX_MODE", "local").lower() == "docker":
            result = _run_docker(path, timeout)
        else:
            result = _run_local(path, workdir, timeout)
    except subprocess.TimeoutExpired:
        return {"passed": False, "error_type": "timeout", "error": "Time limit exceeded", "output": ""}
    finally:
        try:
            os.remove(path)
            os.rmdir(workdir)
        except OSError:
            pass

    stdout = result.stdout or ""
    finished = token in stdout
    stdout = stdout.replace(token, "").strip()[:MAX_OUTPUT_CHARS]
    error = (result.stderr or "").replace(path, "solution.py").replace("/sandbox/run.py", "solution.py")
    error = error.replace(token, "").strip()[-MAX_OUTPUT_CHARS:]

    passed = result.returncode == 0 and finished
    if passed:
        error_type = "none"
    elif "SyntaxError" in error or "IndentationError" in error:
        error_type = "syntax"
    elif "NameError" in error:
        error_type = "name"
    elif "AssertionError" in error:
        error_type = "logic"
    else:
        error_type = "runtime"
        if not error:
            error = "Program ended before the tests finished."
    return {"passed": passed, "error_type": error_type, "error": error, "output": stdout}


def grade_submission(student_code: str, test_lines: List[str], timeout: int = 3) -> Dict[str, Any]:
    """Run every test line; return pass count, overall correctness and the first error."""
    passed = 0
    error_type = "none"
    first_error: Optional[str] = None
    for line in test_lines:
        result = run_code(student_code, line, timeout=timeout)
        if result["passed"]:
            passed += 1
            continue
        if first_error is None:
            error_type, first_error = result["error_type"], result["error"]
        if result["error_type"] in {"blocked", "empty", "syntax"}:
            break  # every other test would fail the same way
    total = len(test_lines)
    return {
        "passed": passed,
        "total": total,
        "correct": total > 0 and passed == total,
        "error_type": error_type,
        "error": first_error,
    }


def count_passed_tests(student_code: str, test_lines: List[str]) -> int:
    return grade_submission(student_code, test_lines)["passed"]
