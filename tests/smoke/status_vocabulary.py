"""Position freeze rule + write-mode surface (normal / jump only)."""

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


def _seeded_modes_wt(update: Path, root: Path, tmpdir: Path) -> Path:
    wt = tmpdir / "modes"
    wt.mkdir()
    seed = _summary(
        wt,
        "seed.json",
        {
            "completed_step": "execute",
            "next_step": "review",
        },
    )
    proc, _ = _write(update, root, wt, seed)
    if proc.returncode != 0:
        raise AssertionError(f"fail: seed write: {proc.stderr}")
    return wt


def test_given_the_update_status_script_and_routing_contract_when_read_then_completed_status_is_gone(
    root: Path,
) -> None:
    """Given the update status script and routing contract, when read, then completed status is gone."""
    update = _update(root)
    # completed_status is deleted: a sheep that could not finish says so with
    # open_questions, and the outcome word is nobody's input.
    if "completed_status" in update.read_text(encoding="utf-8"):
        raise AssertionError("fail: completed_status is back in update-status.py")

    routing = json.loads(
        (root / "workflow-runtime/skills/nicki/routing.json").read_text(encoding="utf-8")
    )
    contract = routing.get("sheep_return_contract") or {}
    if "completed_status" in json.dumps(contract):
        raise AssertionError("fail: completed_status is back in the sheep return contract")


def test_given_a_fresh_worktree_when_a_spec_summary_has_empty_or_open_questions_then_routing_advances_or_the_position_is_held(
    root: Path,
) -> None:
    """Given a fresh worktree, when a spec summary has empty or open questions, then routing advances or the position is held."""
    update = _update(root)
    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)

        # Empty open_questions advances by routing; non-empty holds the position
        # at the step that just ran. Both on a fresh worktree with no status yet.
        for name, questions, want_next in (
            ("clear", [], "gherkin"),
            ("held-string", ["CTA link /contact or /demo?"], "spec"),
            ("held-entry", [{"question": "CTA link?", "options": ["/contact", "/demo"]}], "spec"),
        ):
            wt = tmpdir / name
            wt.mkdir()
            s = _summary(wt, "summary.json", {"completed_step": "spec", "open_questions": questions})
            proc, out = _write(update, root, wt, s)
            if proc.returncode != 0 or out.get("written") is not True:
                raise AssertionError(f"fail: {name} should write: {proc.stdout}{proc.stderr}")
            task = _status(wt).get("task") or {}
            if "completed_steps" in task:
                raise AssertionError("fail: status must not write completed_steps")
            if task.get("current_step") != "spec":
                raise AssertionError(f"fail: {name} current_step {task.get('current_step')!r}")
            if task.get("next_step") != want_next:
                raise AssertionError(
                    f"fail: {name} next_step {task.get('next_step')!r} != {want_next!r}"
                )


def test_given_a_review_summary_with_open_questions_when_it_names_next_step_then_the_explicit_verdict_outranks_the_hold(
    root: Path,
) -> None:
    """Given a review summary with open questions, when it names next step, then the explicit verdict outranks the hold."""
    update = _update(root)
    with tempfile.TemporaryDirectory() as tmp:
        wt = Path(tmp) / "verdict"
        wt.mkdir()
        s = _summary(
            wt,
            "summary.json",
            {
                "completed_step": "review",
                "next_step": "acceptance",
                "open_questions": ["Should the empty state ship in this task?"],
            },
        )
        proc, out = _write(update, root, wt, s)
        if proc.returncode != 0 or out.get("next_step") != "acceptance":
            raise AssertionError(f"fail: explicit next_step must outrank the hold: {out}")


def test_given_a_task_positioned_at_review_when_a_second_blocked_write_arrives_then_next_step_stays_at_review(
    root: Path,
) -> None:
    """Given a task positioned at review, when a second blocked write arrives, then next step stays at review."""
    update = _update(root)
    with tempfile.TemporaryDirectory() as tmp:
        # The held position is whatever next_step already said, not blindly the
        # completed step: a second blocked write does not walk the task backwards.
        wt = Path(tmp) / "rehold"
        wt.mkdir()
        seed = _summary(wt, "seed.json", {"completed_step": "execute"})
        proc, out = _write(update, root, wt, seed)
        if proc.returncode != 0 or out.get("next_step") != "review":
            raise AssertionError(f"fail: seed write: {out}{proc.stderr}")
        s = _summary(
            wt,
            "blocked.json",
            {"completed_step": "review", "open_questions": ["Is the flaky test in scope?"]},
        )
        proc, out = _write(update, root, wt, s)
        if proc.returncode != 0 or out.get("next_step") != "review":
            raise AssertionError(f"fail: hold should keep next_step at review: {out}")


def test_given_a_seeded_worktree_when_adhoc_or_unknown_modes_are_passed_then_the_cli_rejects_them_without_side_effects(
    root: Path,
) -> None:
    """Given a seeded worktree, when adhoc or unknown modes are passed, then the cli rejects them without side effects."""
    update = _update(root)
    with tempfile.TemporaryDirectory() as tmp:
        wt = _seeded_modes_wt(update, root, Path(tmp))

        # Ad-hoc is a directly-invoked sheep, not a write mode — the CLI must refuse it.
        # Unknown modes go the same way: argparse rejects before anything is written.
        thin = _summary(wt, "thin.json", {"open_questions": []})
        for mode in ("adhoc", "sideways"):
            proc = run_py(
                update,
                "--worktree",
                str(wt),
                "--json-path",
                str(thin),
                "--step",
                "gherkin",
                "--mode",
                mode,
                cwd=root,
            )
            if proc.returncode == 0:
                raise AssertionError(f"fail: --mode {mode} should be rejected")

        if ((_status(wt).get("task")) or {}).get("side_effects"):
            raise AssertionError("fail: rejected modes must not log side effects")


def test_given_a_seeded_worktree_when_a_summary_has_a_completed_step_and_no_next_step_then_routing_derives_it(
    root: Path,
) -> None:
    """Given a seeded worktree, when a summary has a completed step and no next step, then routing derives it."""
    update = _update(root)
    with tempfile.TemporaryDirectory() as tmp:
        wt = _seeded_modes_wt(update, root, Path(tmp))
        # With a completed step, next_step comes from routing — summary may omit it.
        s = _summary(wt, "no-next.json", {"completed_step": "spec", "artifact": "current-task/specs/x.json"})
        proc, out = _write(update, root, wt, s)
        if proc.returncode != 0 or out.get("next_step") != "gherkin":
            raise AssertionError(
                f"fail: completed step should derive next_step from routing: {out}"
            )


def test_given_a_seeded_worktree_when_a_position_only_write_omits_next_step_then_it_is_rejected(
    root: Path,
) -> None:
    """Given a seeded worktree, when a position only write omits next step, then it is rejected."""
    update = _update(root)
    with tempfile.TemporaryDirectory() as tmp:
        wt = _seeded_modes_wt(update, root, Path(tmp))
        # Position-only normal write (no completed step) still requires next_step.
        s = _summary(wt, "pos-only-bad.json", {"open_questions": []})
        proc, out = _write(update, root, wt, s)
        if proc.returncode != 1 or not any(
            "next_step" in e for e in out.get("errors", [])
        ):
            raise AssertionError("fail: position-only write must still require next_step")
