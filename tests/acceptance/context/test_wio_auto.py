# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for `WIO_AUTO` in `wio context` (AC-1, AC-3)."""

from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio
    from tests.sandbox import Sandbox

_CONTEXT_CONFIG = """\
[works.defaults.actions]
deliver = ["work", "skilled", "confirm"]

[actions.deliver]
description = "Deliver context test"

[stages.work]
goal = "Implement the change cleanly."

[stages.skilled]
skill = "example"

[stages.confirm]
gate = true
judge = "human"
"""

_CONTEXT_WORK = """\
<!-- wio
id = "bbb222"
roots = []
depends_on = []
-->

# Context Auto Work

Verify context stage guidance under WIO_AUTO.
"""


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_wio_context_human_gate_reflects_wio_auto(wio: Wio, sandbox: Sandbox) -> None:
    """AC-3: `wio context` reports active WIO_AUTO bypass on a human gate."""
    # Given a repository with goal, skill, and judge = "human" stages
    wio.fixture("context/unreadable")
    wio.put(".agents/wio/config.toml", _CONTEXT_CONFIG.encode("utf-8"))
    wio.put(".agents/wio/works/context-auto/README.md", _CONTEXT_WORK.encode("utf-8"))
    wio.put(".agents/skills/example/SKILL.md", b"Follow the skill.\n")

    # When wio context runs for confirm, work, and skilled with WIO_AUTO off/on
    manual_confirm = wio.run(["context", "bbb222", "deliver", "confirm"])
    manual_work = wio.run(["context", "bbb222", "deliver", "work"])
    manual_skill = wio.run(["context", "bbb222", "deliver", "skilled"])
    sandbox.env["WIO_AUTO"] = "1"
    auto_confirm = wio.run(["context", "bbb222", "deliver", "confirm"])
    auto_work = wio.run(["context", "bbb222", "deliver", "work"])
    auto_skill = wio.run(["context", "bbb222", "deliver", "skilled"])

    # Then WIO_AUTO updates human-gate guidance while leaving non-human unchanged
    assert manual_confirm.exit_code == 0
    assert "--judge human" in manual_confirm.stdout
    assert auto_confirm.exit_code == 0
    assert "WIO_AUTO" in auto_confirm.stdout
    assert "bypass" in auto_confirm.stdout.lower()
    assert "--judge human" not in auto_confirm.stdout
    assert (manual_work.exit_code, auto_work.exit_code) == (0, 0)
    assert auto_work.stdout == manual_work.stdout
    assert (manual_skill.exit_code, auto_skill.exit_code) == (0, 0)
    assert auto_skill.stdout == manual_skill.stdout


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_wio_context_rejects_invalid_wio_auto_with_exit_2(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-1: invalid WIO_AUTO exits 2 with empty stdout on any valid context call."""
    # Given a repository and an invalid WIO_AUTO value on a non-human stage
    wio.fixture("context/unreadable")
    wio.put(".agents/wio/config.toml", _CONTEXT_CONFIG.encode("utf-8"))
    wio.put(".agents/wio/works/context-auto/README.md", _CONTEXT_WORK.encode("utf-8"))
    wio.put(".agents/skills/example/SKILL.md", b"Follow the skill.\n")
    sandbox.env["WIO_AUTO"] = "bogus"

    # When wio context runs for the non-human work stage
    result = wio.run(["context", "bbb222", "deliver", "work"])

    # Then it exits 2 with empty stdout and names WIO_AUTO on stderr
    assert result.exit_code == 2
    assert result.stdout == ""
    assert "WIO_AUTO" in result.stderr
