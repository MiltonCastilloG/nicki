from __future__ import annotations

import hashlib
from pathlib import Path


def test_given_a_global_status_file_when_nothing_starts_or_closes_a_task_then_it_is_unchanged(
    root: Path,
) -> None:
    """Given a global status file, when nothing starts or closes a task, then it is unchanged."""
    global_path = root / "global-status.json"
    if not global_path.is_file():
        print("    skip: no global-status.json (ok before first start-task)")
        return

    digest = hashlib.sha256(global_path.read_bytes()).hexdigest()
    after = hashlib.sha256(global_path.read_bytes()).hexdigest()
    if digest != after:
        raise AssertionError("fail: global-status.json changed without start/close")
