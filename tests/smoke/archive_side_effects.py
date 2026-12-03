"""Archive process must surface task.side_effects (flexibility step 8 / A5)."""

from __future__ import annotations

from pathlib import Path

FORMAT = "workflow-runtime/skills/task-archive/archive-format.md"
SKILL = "workflow-runtime/skills/task-archive/SKILL.md"
NICKI = "workflow-runtime/agents/nicki.md"

# Contract needles — archive drafts from these docs, so prose is the authority.
# Sheep only points at the skill; side_effects language lives in skill + format.
NEEDLES = (
    (FORMAT, "task.side_effects"),
    (FORMAT, "<mode> <step> at <at>"),
    (FORMAT, "no artifact"),
    (FORMAT, "append one `process` row per"),
    (SKILL, "side_effects"),
    (NICKI, "--mode jump --step <target>"),
)


def test_given_the_archive_skill_and_format_docs_when_read_then_side_effects_language_is_present(
    root: Path,
) -> None:
    """Given the archive skill and format docs, when read, then side effects language is present."""
    failures: list[str] = []
    for rel, needle in NEEDLES:
        text = (root / rel).read_text(encoding="utf-8")
        if needle not in text:
            failures.append(f"fail: {rel} missing {needle!r}")

    if failures:
        raise AssertionError("\n".join(failures))
