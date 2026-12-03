"""Retired readiness_routing and operational artifact keys stay gone."""

from __future__ import annotations

import json
from pathlib import Path


def _routing(root: Path) -> dict:
    return json.loads(
        (root / "workflow-runtime/skills/nicki/routing.json").read_text(encoding="utf-8")
    )


def test_given_the_routing_file_when_read_then_readiness_routing_is_removed(root: Path) -> None:
    """Given the routing file, when read, then readiness routing is removed."""
    if _routing(root).get("readiness_routing"):
        raise AssertionError("fail: readiness_routing must be removed")


def test_given_the_operational_steps_when_routing_is_read_then_none_declares_an_artifact_key(
    root: Path,
) -> None:
    """Given the operational steps, when routing is read, then none declares an artifact key."""
    steps = _routing(root).get("steps") or {}
    for name in ("review", "sync", "integrate", "execute", "acceptance", "fix", "close"):
        if (steps.get(name) or {}).get("artifact_key"):
            raise AssertionError(f"fail: {name} must not declare artifact_key")


def test_given_the_document_steps_when_routing_is_read_then_each_declares_an_artifact_key(
    root: Path,
) -> None:
    """Given the document steps, when routing is read, then each declares an artifact key."""
    steps = _routing(root).get("steps") or {}
    for name in ("gherkin", "spec", "subtasks", "archive"):
        if not (steps.get(name) or {}).get("artifact_key"):
            raise AssertionError(f"fail: document step {name} needs artifact_key")
