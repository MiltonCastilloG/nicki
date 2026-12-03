"""Review fixes persist, archive clears erased pointers, task title is one line."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from tests.smoke._helpers import run_py, script


def _write(update: Path, root: Path, wt: Path, payload: dict, *extra: str) -> dict:
    wt.mkdir(parents=True, exist_ok=True)
    summary = wt / "summary.json"
    summary.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    proc = run_py(
        update, "--worktree", str(wt), "--json-path", str(summary), *extra, cwd=root
    )
    if proc.returncode != 0:
        raise AssertionError(f"fail: update-status exit {proc.returncode}: {proc.stdout}")
    return json.loads(proc.stdout.strip())


def _status(wt: Path) -> dict:
    return json.loads((wt / "current-task/status.json").read_text(encoding="utf-8"))


_UPDATE = "workflow-runtime/skills/current-task-update/scripts/update-status.py"
LONG_TEXT = "Add dark mode toggle\n\nThe settings page needs a toggle. " + "More detail. " * 20


def test_given_a_worktree_after_execute_when_review_completes_with_fix_lines_then_status_keeps_them_until_a_clean_re_review_and_rejects_non_string_fixes(
    root: Path,
) -> None:
    """Given a worktree after execute, when review completes with fix lines, then status keeps them until a clean re review and rejects non string fixes."""
    update = script(root, _UPDATE)
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        wt = base / "fixes"
        _write(update, root, wt, {}, "--step", "execute")
        _write(
            update, root, wt,
            {"next_step": "execute", "fixes": ["- [ ] Fix A", " - [ ] Fix B "]},
            "--step", "review",
        )
        # status.json holds the lines for a later run to read
        if _status(wt).get("review") != {"fixes": ["- [ ] Fix A", "- [ ] Fix B"]}:
            raise AssertionError(f"fail: review.fixes not persisted: {_status(wt)}")
        # a later write without fixes keeps them
        _write(update, root, wt, {}, "--step", "subtasks")
        if not (_status(wt).get("review") or {}).get("fixes"):
            raise AssertionError("fail: review.fixes lost by unrelated write")
        # a clean re-review (empty list) clears them
        _write(update, root, wt, {"fixes": []}, "--step", "review")
        if "review" in _status(wt):
            raise AssertionError("fail: empty fixes should clear review")
        # non-string fixes are an input error
        wt_bad = base / "fixes-bad"
        _write(update, root, wt_bad, {}, "--step", "execute")
        summary = wt_bad / "bad.json"
        summary.write_text(json.dumps({"fixes": "nope"}), encoding="utf-8")
        proc = run_py(
            update, "--worktree", str(wt_bad), "--json-path", str(summary),
            "--step", "review", cwd=root,
        )
        if proc.returncode == 0:
            raise AssertionError("fail: non-list fixes must be rejected")


def test_given_a_status_listing_story_spec_and_subtasks_when_archive_completes_then_spec_and_subtasks_pointers_are_gone(
    root: Path,
) -> None:
    """Given a status listing story spec and subtasks, when archive completes, then spec and subtasks pointers are gone."""
    update = script(root, _UPDATE)
    with tempfile.TemporaryDirectory() as tmp:
        wt2 = Path(tmp) / "archive"
        _write(update, root, wt2, {"artifact": "current-task/specs/a.json"}, "--step", "spec")
        _write(update, root, wt2, {"artifact": "current-task/story.md"}, "--step", "gherkin")
        _write(update, root, wt2, {"artifact": "current-task/subtasks/a.md"}, "--step", "subtasks")
        _write(update, root, wt2, {"artifact": "docs/archive/a/report.json"}, "--step", "archive")
        # spec and subtasks pointers are gone, story and archive remain
        arts = _status(wt2)["artifacts"]
        if "spec" in arts or "subtasks" in arts:
            raise AssertionError(f"fail: stale pointers after archive: {arts}")
        if arts.get("story") != "current-task/story.md" or not arts.get("archive"):
            raise AssertionError(f"fail: story/archive pointers must remain: {arts}")


def test_given_a_status_with_a_spec_pointer_when_archive_is_held_by_open_questions_then_the_pointer_is_kept(
    root: Path,
) -> None:
    """Given a status with a spec pointer, when archive is held by open questions, then the pointer is kept."""
    update = script(root, _UPDATE)
    with tempfile.TemporaryDirectory() as tmp:
        wt3 = Path(tmp) / "archive-held"
        _write(update, root, wt3, {"artifact": "current-task/specs/a.json"}, "--step", "spec")
        _write(update, root, wt3, {"open_questions": ["where?"]}, "--step", "archive")
        if "spec" not in _status(wt3)["artifacts"]:
            raise AssertionError("fail: blocked archive must keep pointers")


def test_given_a_new_status_file_when_start_carries_a_multi_line_original_then_the_title_is_one_line(
    root: Path,
) -> None:
    """Given a new status file, when start carries a multi line original, then the title is one line."""
    update = script(root, _UPDATE)
    with tempfile.TemporaryDirectory() as tmp:
        wt4 = Path(tmp) / "title"
        _write(update, root, wt4, {"task": {"original": LONG_TEXT}}, "--step", "start")
        task = _status(wt4)["task"]
        if task["original"] != "Add dark mode toggle" or "\n" in task["original"]:
            raise AssertionError(f"fail: original not one-line title: {task['original']!r}")


def test_given_a_new_status_file_when_start_carries_one_very_long_line_then_the_title_is_capped(
    root: Path,
) -> None:
    """Given a new status file, when start carries one very long line, then the title is capped."""
    update = script(root, _UPDATE)
    with tempfile.TemporaryDirectory() as tmp:
        wt5 = Path(tmp) / "title-long-line"
        _write(update, root, wt5, {"task": {"original": "x " * 200}}, "--step", "start")
        if len(_status(wt5)["task"]["original"]) > 80:
            raise AssertionError("fail: one-line title must be capped")


def test_given_a_new_status_file_when_start_carries_an_explicit_task_title_then_the_title_wins(
    root: Path,
) -> None:
    """Given a new status file, when start carries an explicit task title, then the title wins."""
    update = script(root, _UPDATE)
    with tempfile.TemporaryDirectory() as tmp:
        wt6 = Path(tmp) / "title-explicit"
        _write(
            update, root, wt6,
            {"task": {"original": LONG_TEXT, "title": "Dark mode"}}, "--step", "start",
        )
        if _status(wt6)["task"]["original"] != "Dark mode":
            raise AssertionError("fail: task.title should win")
