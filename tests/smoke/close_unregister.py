"""unregister-global-status.sh removes only a known full task key and fails on anything else."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from tests.smoke._helpers import script

UNREGISTER = "workflow-runtime/skills/close-scope/scripts/unregister-global-status.sh"

REGISTRY = {
    "active_task": "project-jung:1",
    "tasks": {
        "project-jung:1": {"slug": "billing-payers"},
        "nicki:3": {"slug": "other"},
    },
}


def _run(root: Path, workspace: Path, task_id: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(script(root, UNREGISTER)), str(workspace), task_id],
        capture_output=True,
        text=True,
    )


def _workspace(td: str) -> Path:
    workspace = Path(td)
    (workspace / "global-status.json").write_text(json.dumps(REGISTRY), encoding="utf-8")
    return workspace


def test_given_a_registry_with_the_task_when_unregister_runs_with_the_full_project_key_then_only_that_task_is_removed(
    root: Path,
) -> None:
    """Given a registry with the task, when unregister runs with the full project key, then only that task is removed."""
    with tempfile.TemporaryDirectory() as td:
        workspace = _workspace(td)
        proc = _run(root, workspace, "project-jung:1")
        if proc.returncode != 0:
            raise AssertionError(f"fail: expected exit 0, got {proc.returncode}: {proc.stderr}")
        data = json.loads((workspace / "global-status.json").read_text(encoding="utf-8"))
        if list(data["tasks"]) != ["nicki:3"]:
            raise AssertionError(f"fail: expected only nicki:3 left, got {list(data['tasks'])}")
        if data["active_task"] != "nicki:3":
            raise AssertionError(f"fail: active_task should move to nicki:3, got {data['active_task']}")


def test_given_a_registry_with_the_task_when_unregister_runs_with_the_bare_numeric_id_then_it_exits_non_zero_and_changes_nothing(
    root: Path,
) -> None:
    """Given a registry with the task, when unregister runs with the bare numeric id, then it exits non zero and changes nothing."""
    with tempfile.TemporaryDirectory() as td:
        workspace = _workspace(td)
        before = (workspace / "global-status.json").read_text(encoding="utf-8")
        proc = _run(root, workspace, "1")
        if proc.returncode == 0:
            raise AssertionError("fail: bare id '1' should fail, got exit 0")
        if "not found" not in proc.stderr:
            raise AssertionError(f"fail: expected a not-found error, got: {proc.stderr}")
        after = (workspace / "global-status.json").read_text(encoding="utf-8")
        if after != before:
            raise AssertionError("fail: global-status.json changed on a failed unregister")


def test_given_no_registry_file_when_unregister_runs_then_it_skips_with_exit_zero(
    root: Path,
) -> None:
    """Given no registry file, when unregister runs, then it skips with exit zero."""
    with tempfile.TemporaryDirectory() as td:
        proc = _run(root, Path(td), "project-jung:1")
        if proc.returncode != 0 or "skip" not in proc.stdout:
            raise AssertionError(f"fail: expected skip with exit 0, got {proc.returncode}: {proc.stdout}")
