"""Routing owns pipeline position: next_step_for resolves it."""

from __future__ import annotations

import sys
from pathlib import Path

SLUG = "routing-next"
SCRIPTS_REL = "workflow-runtime/skills/current-task-update/scripts"

EMPTY: dict = {"artifacts": {}}
ARCHIVED = {"artifacts": {"archive": f"docs/archive/{SLUG}/report.json"}}


def _load_resolver(root: Path):
    path = str(root / SCRIPTS_REL)
    if path not in sys.path:
        sys.path.insert(0, path)
    from routing_write import next_step_for  # noqa: PLC0415 — path set above

    return next_step_for


def _check(resolve, step: str, status: dict, expected: str | None, label: str) -> None:
    got = resolve(step, status)
    if got != expected:
        raise AssertionError(f"fail: {label} expected {expected!r}, got {got!r}")


def test_given_a_status_without_archive_when_resolving_each_linear_step_then_next_step_follows_routing(
    root: Path,
) -> None:
    """Given a status without archive, when resolving each linear step, then next step follows routing."""
    resolve = _load_resolver(root)
    _check(resolve, "start", {}, "spec", "start → spec")
    _check(resolve, "spec", EMPTY, "gherkin", "spec → gherkin")
    _check(resolve, "gherkin", EMPTY, "subtasks", "gherkin → subtasks")
    _check(resolve, "execute", EMPTY, "review", "execute → review")
    _check(resolve, "review", EMPTY, "acceptance", "review → acceptance")
    _check(resolve, "acceptance", EMPTY, "sync", "acceptance → sync")
    _check(resolve, "fix", EMPTY, "execute", "fix → execute")
    _check(resolve, "archive", EMPTY, "sync", "archive → sync (second pass)")
    _check(resolve, "integrate", EMPTY, "close", "integrate → close")


def test_given_a_status_without_archive_when_resolving_sync_then_next_step_is_archive(
    root: Path,
) -> None:
    """Given a status without archive, when resolving sync, then next step is archive."""
    _check(_load_resolver(root), "sync", EMPTY, "archive", "first sync → archive")


def test_given_a_status_with_archive_when_resolving_sync_then_next_step_is_integrate(
    root: Path,
) -> None:
    """Given a status with archive, when resolving sync, then next step is integrate."""
    _check(_load_resolver(root), "sync", ARCHIVED, "integrate", "second sync → integrate")


def test_given_the_done_step_when_resolving_next_step_then_there_is_no_successor(
    root: Path,
) -> None:
    """Given the done step, when resolving next step, then there is no successor."""
    _check(_load_resolver(root), "done", EMPTY, None, "done has no successor")


def test_given_an_unknown_step_when_resolving_next_step_then_it_resolves_to_none(
    root: Path,
) -> None:
    """Given an unknown step, when resolving next step, then it resolves to none."""
    _check(_load_resolver(root), "nonsense", EMPTY, None, "unknown step resolves to None")
