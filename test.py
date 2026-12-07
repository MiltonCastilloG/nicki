#!/usr/bin/env python3
"""Run Nicki harness and workflow smoke tests."""

from __future__ import annotations

import inspect
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Allow `python3 test.py` from repo root without installing the package.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.smoke import (  # noqa: E402
    agent_tools,
    archive_side_effects,
    bootstrap_contract,
    close_unregister,
    errors_append,
    git_tail,
    harness_failure,
    jump_mode,
    path_resolution,
    readiness_mapping,
    routing_next_step,
    routing_write,
    rule_drift,
    status_boundary,
    status_repairs,
    status_update,
    status_vocabulary,
)

MODULES = [
    ("agent_tools", agent_tools),
    ("harness_failure", harness_failure),
    ("errors_append", errors_append),
    ("bootstrap_contract", bootstrap_contract),
    ("status_update", status_update),
    ("status_vocabulary", status_vocabulary),
    ("status_boundary", status_boundary),
    ("status_repairs", status_repairs),
    ("readiness_mapping", readiness_mapping),
    ("routing_next_step", routing_next_step),
    ("routing_write", routing_write),
    ("git_tail", git_tail),
    ("archive_side_effects", archive_side_effects),
    ("close_unregister", close_unregister),
    ("jump_mode", jump_mode),
    ("rule_drift", rule_drift),
    ("path_resolution", path_resolution),
]


GHERKIN_NAME = re.compile(r"^test_given_.+_when_.+_then_.+$")


def _slug(sentence: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", sentence.lower()).strip("_")


def _scenarios(module) -> list:
    """Return the module's `test_*` functions in definition order."""
    return [
        fn
        for name, fn in vars(module).items()
        if name.startswith("test_") and inspect.isfunction(fn) and fn.__module__ == module.__name__
    ]


def _title(fn) -> str:
    """Strict Gherkin check: snake_case name and a matching one-line docstring."""
    doc = (fn.__doc__ or "").strip()
    if not GHERKIN_NAME.match(fn.__name__):
        raise SystemExit(f"bad scenario name (need test_given_*_when_*_then_*): {fn.__name__}")
    if not re.match(r"^Given .+, when .+, then .+\.$", doc):
        raise SystemExit(f"bad scenario docstring (need 'Given ..., when ..., then ...'): {fn.__name__}")
    if _slug(doc) != fn.__name__[len("test_"):]:
        raise SystemExit(f"docstring does not match function name: {fn.__name__}")
    return doc


def main() -> int:
    count = 0
    for name, module in MODULES:
        print(f"==> {name}")
        scenarios = _scenarios(module)
        if not scenarios:
            raise SystemExit(f"{name}: no test_given_*_when_*_then_* scenarios found")
        for fn in scenarios:
            title = _title(fn)
            try:
                fn(ROOT)
            except BaseException:
                print(f"  FAIL {title}")
                raise
            print(f"  PASS {title}")
            count += 1
    print(f"test: all smoke passed ({count} scenarios)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
