"""Write path derives next_step and document artifact keys from routing."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from tests.smoke._helpers import run_py, script


def _summary(tmp: Path, name: str, payload: dict) -> Path:
    path = tmp / name
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def _write(update: Path, root: Path, worktree: Path, summary: Path, *extra: str):
    proc = run_py(
        update, "--worktree", str(worktree), "--json-path", str(summary), *extra, cwd=root
    )
    out = json.loads(proc.stdout.strip()) if proc.stdout.strip() else {}
    return proc, out


def _status(worktree: Path) -> dict:
    return json.loads((worktree / "current-task/status.json").read_text(encoding="utf-8"))


def _update(root: Path) -> Path:
    return script(root, "workflow-runtime/skills/current-task-update/scripts/update-status.py")


def _steps(root: Path) -> dict:
    routing = json.loads(
        (root / "workflow-runtime/skills/nicki/routing.json").read_text(encoding="utf-8")
    )
    return routing.get("steps") or {}


def _spec_blocked_wt(update: Path, root: Path, tmpdir: Path) -> Path:
    wt4 = tmpdir / "blocked"
    wt4.mkdir()
    seed = _summary(
        wt4,
        "seed.json",
        {"artifact": "current-task/specs/a.json"},
    )
    _write(update, root, wt4, seed, "--step", "spec")
    return wt4


def test_given_a_fresh_worktree_when_a_spec_artifact_is_written_by_step_then_routing_supplies_next_step_and_the_artifact_key(
    root: Path,
) -> None:
    """Given a fresh worktree, when a spec artifact is written by step, then routing supplies next step and the artifact key."""
    update = _update(root)
    steps = _steps(root)
    with tempfile.TemporaryDirectory() as tmp:
        wt = Path(tmp) / "from-step"
        wt.mkdir()
        s = _summary(
            wt,
            "summary.json",
            {"artifact": "current-task/specs/foo.json"},
        )
        proc, out = _write(update, root, wt, s, "--step", "spec")
        if proc.returncode != 0 or out.get("written") is not True:
            raise AssertionError(f"fail: --step write: {proc.stdout}{proc.stderr}")
        if out.get("next_step") != steps["spec"]["default_next_step"]:
            raise AssertionError(f"fail: expected routing next_step, got {out}")
        if (_status(wt).get("artifacts") or {}).get("spec") != "current-task/specs/foo.json":
            raise AssertionError("fail: artifact_key from routing should set artifacts.spec")


def test_given_a_worktree_with_a_spec_when_the_subtasks_summary_names_next_step_then_the_summary_next_step_wins(
    root: Path,
) -> None:
    """Given a worktree with a spec, when the subtasks summary names next step, then the summary next step wins."""
    update = _update(root)
    with tempfile.TemporaryDirectory() as tmp:
        wt = Path(tmp) / "from-step"
        wt.mkdir()
        s = _summary(wt, "summary.json", {"artifact": "current-task/specs/foo.json"})
        _write(update, root, wt, s, "--step", "spec")
        # Nicki override: summary next_step wins when present.
        s = _summary(
            wt,
            "override.json",
            {
                "next_step": "execute",
                "artifact": "current-task/subtasks/foo.md",
            },
        )
        proc, out = _write(update, root, wt, s, "--step", "subtasks")
        if out.get("next_step") != "execute":
            raise AssertionError(f"fail: summary next_step should win: {out}")


def test_given_a_worktree_after_acceptance_when_sync_runs_twice_then_next_step_goes_to_archive_then_integrate(
    root: Path,
) -> None:
    """Given a worktree after acceptance, when sync runs twice, then next step goes to archive then integrate."""
    update = _update(root)
    with tempfile.TemporaryDirectory() as tmp:
        # Git tail: first sync → archive; second sync (archive set) → integrate.
        wt2 = Path(tmp) / "git-tail"
        wt2.mkdir()
        seed = _summary(wt2, "seed.json", {})
        proc, out = _write(update, root, wt2, seed, "--step", "acceptance")
        if proc.returncode != 0 or out.get("next_step") != "sync":
            raise AssertionError(f"fail: acceptance → sync: {out}")

        first = _summary(wt2, "sync1.json", {})
        proc, out = _write(update, root, wt2, first, "--step", "sync")
        if out.get("next_step") != "archive":
            raise AssertionError(f"fail: first sync → archive: {out}")
        if (_status(wt2).get("artifacts") or {}).get("sync"):
            raise AssertionError("fail: sync must not set artifacts.sync")

        status = _status(wt2)
        status["artifacts"]["archive"] = "docs/archive/foo/report.json"
        (wt2 / "current-task/status.json").write_text(
            json.dumps(status, indent=2) + "\n", encoding="utf-8"
        )

        second = _summary(wt2, "sync2.json", {})
        proc, out = _write(update, root, wt2, second, "--step", "sync")
        if out.get("next_step") != "integrate":
            raise AssertionError(f"fail: second sync → integrate: {out}")


def test_given_a_worktree_after_execute_when_review_completes_then_it_defaults_to_acceptance_and_nicki_can_override_to_execute(
    root: Path,
) -> None:
    """Given a worktree after execute, when review completes, then it defaults to acceptance and nicki can override to execute."""
    update = _update(root)
    with tempfile.TemporaryDirectory() as tmp:
        wt3 = Path(tmp) / "review"
        wt3.mkdir()
        seed = _summary(wt3, "seed.json", {})
        _write(update, root, wt3, seed, "--step", "execute")
        rev = _summary(wt3, "review.json", {})
        proc, out = _write(update, root, wt3, rev, "--step", "review")
        if out.get("next_step") != "acceptance":
            raise AssertionError(f"fail: review → acceptance: {out}")
        if (_status(wt3).get("artifacts") or {}).get("review_validation"):
            raise AssertionError("fail: review must not set review_validation")

        fix = _summary(wt3, "fix.json", {"next_step": "execute"})
        proc, out = _write(update, root, wt3, fix, "--step", "review")
        if out.get("next_step") != "execute":
            raise AssertionError(f"fail: Nicki next_step override after review: {out}")


def test_given_a_worktree_with_a_spec_when_the_subtasks_step_returns_open_questions_then_next_step_does_not_advance(
    root: Path,
) -> None:
    """Given a worktree with a spec, when the subtasks step returns open questions, then next step does not advance."""
    update = _update(root)
    with tempfile.TemporaryDirectory() as tmp:
        wt4 = _spec_blocked_wt(update, root, Path(tmp))
        before = (_status(wt4).get("task") or {}).get("next_step")
        blocked = _summary(
            wt4,
            "blocked.json",
            {"open_questions": [{"question": "which CTA?"}]},
        )
        proc, out = _write(update, root, wt4, blocked, "--step", "subtasks")
        after = (_status(wt4).get("task") or {}).get("next_step")
        if after != before:
            raise AssertionError(f"fail: blocked must not advance next_step ({before} → {after})")


def test_given_a_worktree_with_a_spec_pointer_when_fallback_writes_under_the_spec_step_without_an_artifact_then_the_pointer_is_unchanged(
    root: Path,
) -> None:
    """Given a worktree with a spec pointer, when fallback writes under the spec step without an artifact, then the pointer is unchanged."""
    update = _update(root)
    with tempfile.TemporaryDirectory() as tmp:
        wt4 = _spec_blocked_wt(update, root, Path(tmp))
        # Fallback runs under the blocked step's --step and returns no artifact.
        # An errors-file artifact here would overwrite that step's pointer.
        spec_pointer = (_status(wt4).get("artifacts") or {}).get("spec")
        fallback = _summary(
            wt4,
            "fallback.json",
            {"open_questions": [{"question": "retry sheep-spec or skip?"}]},
        )
        _write(update, root, wt4, fallback, "--step", "spec")
        if (_status(wt4).get("artifacts") or {}).get("spec") != spec_pointer:
            raise AssertionError("fail: artifact-less write must leave the step pointer alone")


def test_given_the_routing_steps_when_artifact_keys_are_collected_then_only_document_steps_declare_them(
    root: Path,
) -> None:
    """Given the routing steps, when artifact keys are collected, then only document steps declare them."""
    declared = {
        name: cfg.get("artifact_key")
        for name, cfg in _steps(root).items()
        if cfg.get("artifact_key")
    }
    if set(declared) != {"gherkin", "spec", "subtasks", "archive"}:
        raise AssertionError(f"fail: unexpected artifact_key map: {declared}")
    if declared.get("review") or declared.get("sync") or declared.get("integrate"):
        raise AssertionError("fail: operational steps must not declare artifact_key")
