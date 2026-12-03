"""Git tail structure: the sync/integrate sheep exist, the retired per-verb sheep do not."""

from __future__ import annotations

import json
from pathlib import Path

REQUIRED = (
    "workflow-runtime/agents/sheep-sync.md",
    "workflow-runtime/skills/sync-task/SKILL.md",
    "workflow-runtime/agents/sheep-integrate.md",
    "workflow-runtime/skills/integrate-task/SKILL.md",
)

RETIRED = (
    "workflow-runtime/agents/commit-task.md",
    "workflow-runtime/agents/push-task.md",
    "workflow-runtime/agents/merge-task.md",
    "workflow-runtime/agents/publish-task.md",
)

# Routing must keep a sheep for each git-tail step, since Nicki spawns from that value.
TAIL_SHEEP = {
    "sync": "sheep-sync",
    "archive": "sheep-archive",
    "integrate": "sheep-integrate",
    "close": "sheep-close",
}


def test_given_the_runtime_tree_when_checking_git_tail_files_then_sync_and_integrate_sheep_exist(
    root: Path,
) -> None:
    """Given the runtime tree, when checking git tail files, then sync and integrate sheep exist."""
    failures = [f"fail: missing {rel}" for rel in REQUIRED if not (root / rel).exists()]
    if failures:
        raise AssertionError("\n".join(failures))


def test_given_the_runtime_tree_when_checking_retired_files_then_per_verb_sheep_are_removed(
    root: Path,
) -> None:
    """Given the runtime tree, when checking retired files, then per verb sheep are removed."""
    failures = [f"fail: {rel} should be removed" for rel in RETIRED if (root / rel).exists()]
    if failures:
        raise AssertionError("\n".join(failures))


def test_given_the_routing_file_when_reading_git_tail_steps_then_each_names_its_sheep(
    root: Path,
) -> None:
    """Given the routing file, when reading git tail steps, then each names its sheep."""
    steps = (
        json.loads((root / "workflow-runtime/skills/nicki/routing.json").read_text(encoding="utf-8")).get(
            "steps"
        )
        or {}
    )
    failures: list[str] = []
    for step, sheep in TAIL_SHEEP.items():
        got = (steps.get(step) or {}).get("sheep")
        if got != sheep:
            failures.append(f"fail: routing {step}.sheep is {got!r}, expected {sheep!r}")
    if failures:
        raise AssertionError("\n".join(failures))


def test_given_the_sheep_agent_files_when_scanned_then_none_holds_workflow_knowledge(
    root: Path,
) -> None:
    """Given the sheep agent files, when scanned, then none holds workflow knowledge."""
    # Decision 4: sheep hold no workflow knowledge — no Gate: prose, no next_step.
    failures: list[str] = []
    banned = ("**Gate:**", "next_step:", '"next_step"', "completed_step:")
    for path in sorted((root / "workflow-runtime/agents").glob("sheep-*.md")):
        if path.name == "sheep-status.md":
            continue  # documents the write CLI, may mention the fields by name
        text = path.read_text(encoding="utf-8")
        for needle in banned:
            if needle in text:
                failures.append(f"fail: {path.name} still contains workflow text {needle!r}")
    if failures:
        raise AssertionError("\n".join(failures))
