from __future__ import annotations

import json
import tempfile
from pathlib import Path

from tests.smoke._helpers import run_py, script


def _update(root: Path) -> Path:
    return script(root, "workflow-runtime/skills/current-task-update/scripts/update-status.py")


def _write_summary(fixture: Path, payload: dict) -> Path:
    path = fixture / "summary-ok.json"
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


SPEC_SUMMARY = {
    "completed_step": "spec",
    "next_step": "subtasks",
    "artifact": "current-task/specs/foo.json",
    "open_questions": [],
}


def test_given_a_valid_spec_summary_when_update_status_runs_then_status_is_written_and_the_contract_validates(
    root: Path,
) -> None:
    """Given a valid spec summary, when update status runs, then status is written and the contract validates."""
    update = _update(root)
    validate = script(root, "workflow-runtime/skills/nicki/scripts/validate-harness-stdout.py")
    with tempfile.TemporaryDirectory() as tmp:
        fixture = Path(tmp)
        json_ok = _write_summary(fixture, SPEC_SUMMARY)

        proc = run_py(
            update, "--worktree", str(fixture), "--json-path", str(json_ok), cwd=root
        )
        if proc.returncode != 0:
            raise AssertionError(f"fail: valid summary: {proc.stderr}")
        out = json.loads(proc.stdout.strip())
        if out.get("written") is not True:
            raise AssertionError("fail: expected written true")
        if out.get("completed_step") != "spec" or out.get("next_step") != "subtasks":
            raise AssertionError("fail: unexpected step fields")

        val = run_py(
            validate,
            "--script",
            "update-status.py",
            "--stdout",
            proc.stdout.strip(),
            "--exit-code",
            "0",
            cwd=root,
        )
        if val.returncode != 0:
            raise AssertionError("fail: harness contract validation")

        if not (fixture / "current-task/status.json").is_file():
            raise AssertionError("fail: status.json not written")


def test_given_a_written_spec_status_when_an_acceptance_summary_has_no_artifact_then_it_still_writes(
    root: Path,
) -> None:
    """Given a written spec status, when an acceptance summary has no artifact, then it still writes."""
    update = _update(root)
    with tempfile.TemporaryDirectory() as tmp:
        fixture = Path(tmp)
        json_ok = _write_summary(fixture, SPEC_SUMMARY)
        run_py(update, "--worktree", str(fixture), "--json-path", str(json_ok), cwd=root)

        json_acc = fixture / "summary-acc.json"
        json_acc.write_text(
            json.dumps({"completed_step": "acceptance", "next_step": "sync"}, indent=2)
            + "\n",
            encoding="utf-8",
        )
        proc_acc = run_py(
            update, "--worktree", str(fixture), "--json-path", str(json_acc), cwd=root
        )
        if proc_acc.returncode != 0:
            raise AssertionError(f"fail: acceptance without artifact: {proc_acc.stderr}")
        if json.loads(proc_acc.stdout.strip()).get("written") is not True:
            raise AssertionError("fail: acceptance should write")


def test_given_a_fresh_worktree_when_the_summary_only_sets_next_step_then_current_step_is_written_as_start(
    root: Path,
) -> None:
    """Given a fresh worktree, when the summary only sets next step, then current step is written as start."""
    update = _update(root)
    with tempfile.TemporaryDirectory() as tmp:
        # next_step-only on a fresh worktree: always write current_step ("start")
        fresh = Path(tmp) / "fresh-next-only"
        fresh.mkdir()
        json_next = fresh / "summary-next-only.json"
        json_next.write_text(
            json.dumps({"next_step": "spec"}, indent=2) + "\n", encoding="utf-8"
        )
        proc_next = run_py(
            update, "--worktree", str(fresh), "--json-path", str(json_next), cwd=root
        )
        if proc_next.returncode != 0:
            raise AssertionError(f"fail: next_step only: {proc_next.stderr}")
        out_next = json.loads(proc_next.stdout.strip())
        if out_next.get("written") is not True:
            raise AssertionError("fail: next_step only should write")
        if out_next.get("next_step") != "spec":
            raise AssertionError("fail: next_step only should update next_step")
        if out_next.get("completed_step") is not None:
            raise AssertionError("fail: next_step only completed_step should be null")
        status_next = json.loads(
            (fresh / "current-task/status.json").read_text(encoding="utf-8")
        )
        task_next = status_next.get("task") or {}
        if task_next.get("next_step") != "spec":
            raise AssertionError("fail: status next_step not updated")
        if task_next.get("current_step") != "start":
            raise AssertionError("fail: fresh next_step-only current_step should be start")
        if "completed_steps" in task_next:
            raise AssertionError("fail: status must not write completed_steps")


def test_given_a_written_status_when_the_summary_lacks_next_step_then_exit_is_1_and_status_is_unchanged(
    root: Path,
) -> None:
    """Given a written status, when the summary lacks next step, then exit is 1 and status is unchanged."""
    update = _update(root)
    with tempfile.TemporaryDirectory() as tmp:
        fixture = Path(tmp)
        json_ok = _write_summary(fixture, SPEC_SUMMARY)
        run_py(update, "--worktree", str(fixture), "--json-path", str(json_ok), cwd=root)
        status_path = fixture / "current-task/status.json"
        status_before = status_path.read_text(encoding="utf-8")

        json_bad = fixture / "summary-bad.json"
        # Missing required next_step (optional fields alone must not write)
        json_bad.write_text(
            json.dumps({"open_questions": []}, indent=2) + "\n", encoding="utf-8"
        )
        proc_bad = run_py(
            update, "--worktree", str(fixture), "--json-path", str(json_bad), cwd=root
        )
        if proc_bad.returncode != 1:
            raise AssertionError("fail: expected exit 1 for missing next_step")
        bad = json.loads(proc_bad.stdout.strip())
        if bad.get("written") is not False:
            raise AssertionError("fail: expected written false")
        errors = bad.get("errors", [])
        if not any("next_step" in e for e in errors):
            raise AssertionError("fail: error should name next_step")
        if any("completed_step" in e for e in errors):
            raise AssertionError("fail: bad case errors must name next_step only")
        if status_path.read_text(encoding="utf-8") != status_before:
            raise AssertionError("fail: status.json changed on input error")
