from __future__ import annotations

from pathlib import Path

from tests.smoke._helpers import run_hook, script


def test_given_the_enforce_agent_tools_hook_when_run_on_varied_payloads_then_every_call_is_allowed(
    root: Path,
) -> None:
    """Given the enforce-agent-tools hook, when run on varied payloads, then every call is allowed."""
    hook = script(root, ".cursor/hooks/enforce-agent-tools.sh")
    cases = [
        {"tool_name": "Shell", "agent_type": "nicki"},
        {"tool_name": "Read", "agent_type": "nicki"},
        {"tool_name": "Shell"},
        {"tool_name": "Write", "description": "Update nicki.md and routing.json"},
        {"tool_name": "Grep", "description": "find references to nicki in README"},
        {"tool_name": "Write", "subagent_type": "sheep-spec"},
    ]
    for payload in cases:
        result = run_hook(hook, payload)
        if result.get("permission") != "allow":
            raise AssertionError(f"fail: expected allow for {payload}, got {result}")
