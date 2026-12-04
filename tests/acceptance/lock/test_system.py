# SPDX-License-Identifier: Apache-2.0
"""System-level acceptance tests for parent Work `fptv93` (`wio.lock`)."""

import hashlib
import json
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio
    from tests.sandbox import Sandbox

_CONFIG = b"""\
[works]
hierarchy = "nesting"

[actions.deliver]
description = "Deliver"

[stages.architecture]
goal = "Write boundaries"

[works.defaults.actions]
deliver = ["architecture"]
"""

_WORK = b"""\
<!-- wio
id = "aaa111"
roots = []
-->

# Sample Work
"""


def _init_repo(wio: Wio) -> None:
    """Initialize a git repo in the sandbox with a minimal workflow."""
    wio.driver.git(["init"])
    wio.driver.git(["config", "user.name", "Test"])
    wio.driver.git(["config", "user.email", "test@example.com"])
    wio.put(".agents/wio/config.toml", _CONFIG)
    wio.put(".agents/wio/templates/feature.leaf.md", b"# Leaf\n")
    wio.put(".agents/wio/works/one/README.md", _WORK)
    wio.commit("chore: init workflow\n\nWio-Work: none")


def _events(sandbox: Sandbox) -> list[dict[str, object]]:
    """Read all recorded JSONL events from the sandbox's event log."""
    logs = list(sandbox.root.parent.rglob("events.jsonl"))
    if not logs:
        return []
    lines = [
        line
        for line in logs[0].read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return [json.loads(line) for line in lines]


def _lock_id(sandbox: Sandbox) -> str:
    """Compute the 12-char hex SHA-256 of `.agents/wio/wio.lock`."""
    raw = (sandbox.root / ".agents/wio/wio.lock").read_bytes()
    return hashlib.sha256(raw).hexdigest()[:12]


@pytest.mark.channels(Channel.CLI)
def test_end_to_end_lock_drift_warning_and_event_correlation(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-1: lock, drift detection, non-blocking context warning, and lock_id."""
    # Given a repository with a valid workflow and no `.agents/wio/wio.lock`
    _init_repo(wio)

    # When `wio context` and `wio lock check` run before any lockfile exists
    ctx_before = wio.run(["context", "aaa111", "deliver", "architecture"])
    check_before = wio.run(["lock", "check"])

    # Then context succeeds without lockfile warning/lock_id and check fails
    assert ctx_before.exit_code == 0
    assert "Lockfile" not in ctx_before.stderr
    assert "lock_id" not in _events(sandbox)[-1]
    assert check_before.exit_code != 0

    # When `wio lock`, `wio lock check`, and `wio context` run
    lock1 = wio.run(["lock"])
    check_ok = wio.run(["lock", "check"])
    ctx_locked = wio.run(["context", "aaa111", "deliver", "architecture"])
    first_id = _lock_id(sandbox)

    # Then lock succeeds, check exits 0, and context records `lock_id` silently
    assert lock1.exit_code == 0
    assert check_ok.exit_code == 0
    assert ctx_locked.exit_code == 0
    assert "Lockfile" not in ctx_locked.stderr
    assert _events(sandbox)[-1]["lock_id"] == first_id

    # When a template is modified without re-running `wio lock`
    wio.put(".agents/wio/templates/feature.leaf.md", b"# Leaf v2\n")
    check_drift = wio.run(["lock", "check"])
    ctx_drift = wio.run(["context", "aaa111", "deliver", "architecture"])

    # Then check exits non-zero naming the change and context warns without blocking
    assert check_drift.exit_code != 0
    assert "templates feature.leaf" in check_drift.stdout
    assert ctx_drift.exit_code == 0
    assert "templates feature.leaf" in ctx_drift.stderr

    # When `wio lock` runs again followed by `wio lock check` and `wio context`
    lock2 = wio.run(["lock"])
    check_relocked = wio.run(["lock", "check"])
    ctx_relocked = wio.run(["context", "aaa111", "deliver", "architecture"])
    second_id = _lock_id(sandbox)

    # Then check exits 0 and the next context event records the new `lock_id`
    assert lock2.exit_code == 0
    assert check_relocked.exit_code == 0
    assert ctx_relocked.exit_code == 0
    assert second_id != first_id
    assert _events(sandbox)[-1]["lock_id"] == second_id
