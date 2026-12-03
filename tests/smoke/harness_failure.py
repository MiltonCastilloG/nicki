from __future__ import annotations

import json
import tempfile
from pathlib import Path

from tests.smoke._helpers import json_line, run_py, script

BOOTSTRAP_ROUTE = "workflow-runtime/skills/nicki/scripts/bootstrap-context.py"
# Synthetic contract-invalid bootstrap stdout (missing required fields).
BAD_STDOUT = '{"active_task": "t-demo"}'


def _validate_bad_bootstrap(root: Path):
    validate = script(root, "workflow-runtime/skills/nicki/scripts/validate-harness-stdout.py")
    return run_py(
        validate,
        "--script",
        "bootstrap-context.py",
        "--stdout",
        BAD_STDOUT,
        "--exit-code",
        "0",
        cwd=root,
    )


def test_given_bootstrap_stdout_missing_required_fields_when_validated_then_the_contract_is_rejected(
    root: Path,
) -> None:
    """Given bootstrap stdout missing required fields, when validated, then the contract is rejected."""
    val_proc = _validate_bad_bootstrap(root)
    if val_proc.returncode != 1:
        raise AssertionError("fail: validator should reject contract")

    val_json = json_line(val_proc.stdout)
    if val_json.get("valid") is not False or not val_json.get("errors"):
        raise AssertionError(f"fail: expected contract-invalid, got {val_json}")


def test_given_a_summary_without_next_step_when_update_status_rejects_it_then_the_written_false_output_has_a_valid_contract(
    root: Path,
) -> None:
    """Given a summary without next step, when update status rejects it, then the written false output has a valid contract."""
    validate = script(root, "workflow-runtime/skills/nicki/scripts/validate-harness-stdout.py")
    update = script(root, "workflow-runtime/skills/current-task-update/scripts/update-status.py")
    with tempfile.TemporaryDirectory() as td:
        worktree = Path(td) / "wt"
        (worktree / "current-task/specs").mkdir(parents=True)
        # Real update-status input error: valid written:false contract.
        status_path = worktree / "current-task/status.json"
        status_path.write_text(
            json.dumps(
                {
                    "meta": {"schema": "task-status.v2"},
                    "task": {
                        "slug": "harness-fail",
                        "current_step": "spec",
                        "next_step": "gherkin",
                    },
                    "scope": {"worktree_path": str(worktree)},
                    "artifacts": {},
                    "open_questions": [],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        summary = worktree / "summary.json"
        summary.write_text("{}\n", encoding="utf-8")
        deny_proc = run_py(
            update,
            "--worktree",
            str(worktree),
            "--json-path",
            str(summary),
            "--mode",
            "normal",
            cwd=root,
        )
        if deny_proc.returncode != 1:
            raise AssertionError("fail: expected update-status input error exit 1")

        deny_val = run_py(
            validate,
            "--script",
            "update-status.py",
            "--stdout",
            deny_proc.stdout.strip(),
            "--exit-code",
            str(deny_proc.returncode),
            cwd=root,
        )
        deny_json = json_line(deny_val.stdout)
        if deny_json.get("valid") is not True:
            raise AssertionError(f"fail: written:false should have valid contract, got {deny_json}")


def test_given_contract_invalid_bootstrap_stdout_when_append_error_runs_then_errors_json_holds_a_harness_entry(
    root: Path,
) -> None:
    """Given contract invalid bootstrap stdout, when append error runs, then errors json holds a harness entry."""
    append = script(root, "workflow-runtime/skills/errors-recording/scripts/append-error.py")
    val_json = json_line(_validate_bad_bootstrap(root).stdout)
    with tempfile.TemporaryDirectory() as td:
        worktree = Path(td) / "wt"
        (worktree / "current-task/specs").mkdir(parents=True)
        errors_json = worktree / "current-task/specs/errors.json"

        input_json = json.dumps({"argv": ["--worktree", "worktrees/nicki-sheep-fallback"]})
        validation_json = json.dumps(val_json["errors"])

        append_proc = run_py(
            append,
            "--worktree",
            str(worktree),
            "--script-route",
            BOOTSTRAP_ROUTE,
            "--input",
            input_json,
            "--expected-output",
            '{"required_fields":["active_task","status_path","current_step","next_step","sheep"]}',
            "--exit-code",
            "0",
            "--stdout",
            BAD_STDOUT,
            "--validation-errors",
            validation_json,
            cwd=root,
        )
        if append_proc.returncode != 0:
            raise AssertionError(f"fail: append-error failed: {append_proc.stderr}")

        if not errors_json.is_file():
            raise AssertionError("fail: errors.json not created")

        data = json.loads(errors_json.read_text(encoding="utf-8"))
        assert data["meta"]["schema"] == "errors.v1"
        assert len(data["failures"]) >= 1
        last = data["failures"][-1]
        assert last["script_route"] == BOOTSTRAP_ROUTE
        assert "missing field" in " ".join(last["actual"]["validation_errors"] or [])
