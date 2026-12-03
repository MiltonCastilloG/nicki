"""append-error.py creates errors.json and appends distinct entries."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from tests.smoke._helpers import run_py, script

ENTRY_KEYS = ("id", "recorded_at", "script_route", "input", "expected_output", "actual")
ACTUAL_KEYS = ("exit_code", "stdout", "stderr", "validation_errors")


def _append(append: Path, root: Path, worktree: Path, *, route: str, stdout: str, errors: str) -> None:
    proc = run_py(
        append,
        "--worktree",
        str(worktree),
        "--script-route",
        route,
        "--input",
        '{"argv":["--worktree","worktrees/demo","--step","execute"]}',
        "--expected-output",
        '{"required_fields":["active_task","status_path","current_step","next_step","sheep"]}',
        "--exit-code",
        "1",
        "--stdout",
        stdout,
        "--validation-errors",
        errors,
        cwd=root,
    )
    if proc.returncode != 0:
        raise AssertionError(f"fail: append-error exited {proc.returncode}: {proc.stderr}")


def _worktree(td: str) -> tuple[Path, Path]:
    worktree = Path(td) / "wt"
    (worktree / "current-task/specs").mkdir(parents=True)
    return worktree, worktree / "current-task/specs/errors.json"


def _first_append(append: Path, root: Path, worktree: Path) -> None:
    _append(
        append,
        root,
        worktree,
        route="workflow-runtime/skills/nicki/scripts/bootstrap-context.py",
        stdout='{"active_task":"t-demo"}',
        errors='["missing field: next_step"]',
    )


def test_given_no_errors_file_when_append_error_runs_once_then_a_complete_errors_v1_entry_is_written(
    root: Path,
) -> None:
    """Given no errors file, when append error runs once, then a complete errors v1 entry is written."""
    append = script(root, "workflow-runtime/skills/errors-recording/scripts/append-error.py")
    with tempfile.TemporaryDirectory() as td:
        worktree, errors = _worktree(td)
        _first_append(append, root, worktree)
        if not errors.is_file():
            raise AssertionError("fail: errors.json missing after first append")

        data = json.loads(errors.read_text(encoding="utf-8"))
        if data.get("meta", {}).get("schema") != "errors.v1":
            raise AssertionError(f"fail: expected errors.v1 schema, got {data.get('meta')}")
        if len(data["failures"]) != 1:
            raise AssertionError(f"fail: expected one entry, got {len(data['failures'])}")

        entry = data["failures"][0]
        missing = [k for k in ENTRY_KEYS if k not in entry]
        missing += [f"actual.{k}" for k in ACTUAL_KEYS if k not in entry.get("actual", {})]
        if missing:
            raise AssertionError(f"fail: entry missing keys: {missing}")


def test_given_an_errors_file_with_one_entry_when_append_error_runs_again_then_a_distinct_entry_is_added(
    root: Path,
) -> None:
    """Given an errors file with one entry, when append error runs again, then a distinct entry is added."""
    append = script(root, "workflow-runtime/skills/errors-recording/scripts/append-error.py")
    with tempfile.TemporaryDirectory() as td:
        worktree, errors = _worktree(td)
        _first_append(append, root, worktree)
        _append(
            append,
            root,
            worktree,
            route="workflow-runtime/skills/current-task-update/scripts/update-status.py",
            stdout="not json",
            errors='["stdout is not valid JSON"]',
        )
        data = json.loads(errors.read_text(encoding="utf-8"))
        if len(data["failures"]) != 2:
            raise AssertionError(f"fail: expected two entries, got {len(data['failures'])}")
        if len({f["id"] for f in data["failures"]}) != 2:
            raise AssertionError("fail: entries should have distinct ids")
        routes = [f["script_route"] for f in data["failures"]]
        if routes[0] == routes[1]:
            raise AssertionError("fail: second append should record its own script route")
