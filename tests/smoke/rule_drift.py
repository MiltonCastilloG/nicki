"""Committed / installed host rule adapters must match install_common renderers."""

from __future__ import annotations

import tempfile
from pathlib import Path

from install_common import render_claude_md, render_cursor_rule

CURSOR_RULE = ".cursor/rules/nicki-default.mdc"
CLAUDE_MD = "CLAUDE.md"


def test_given_the_committed_cursor_rule_when_compared_to_its_renderer_then_it_matches(
    root: Path,
) -> None:
    """Given the committed cursor rule, when compared to its renderer, then it matches."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_mdc = Path(tmp) / "nicki-default.mdc"
        tmp_mdc.write_text(render_cursor_rule(), encoding="utf-8")
        committed = root / CURSOR_RULE
        if not committed.is_file():
            raise AssertionError(f"fail: missing committed {CURSOR_RULE}")
        if committed.read_bytes() != tmp_mdc.read_bytes():
            raise AssertionError(
                f"fail: {CURSOR_RULE} drifts from install_common.render_cursor_rule()"
            )


def test_given_the_installed_claude_md_when_compared_to_its_renderer_then_it_matches(
    root: Path,
) -> None:
    """Given the installed claude md, when compared to its renderer, then it matches."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_claude = Path(tmp) / "CLAUDE.md"
        tmp_claude.write_text(render_claude_md(), encoding="utf-8")
        installed = root / CLAUDE_MD
        if not installed.is_file():
            raise AssertionError(f"fail: missing installed {CLAUDE_MD} — run python3 install.py")
        if installed.read_bytes() != tmp_claude.read_bytes():
            raise AssertionError(
                f"fail: {CLAUDE_MD} drifts from install_common.render_claude_md()"
            )
