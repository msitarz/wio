# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for `WIO_AUTO` in `wio next` (AC-1, AC-2)."""

import json
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio
    from tests.sandbox import Sandbox

_CONFIG = b"""\
[works.defaults.actions]
deliver = ["work", "confirm"]

[actions.deliver]
description = "Deliver"

[stages.work]
goal = "Do the work."

[stages.confirm]
gate = true
judge = "human"
"""

_WORK = b"""\
<!-- wio
id = "aaa111"
roots = []
depends_on = []
-->

# Sample Work
"""


def _setup_human_gate_repo(wio: Wio) -> None:
    """Create a committed repository with a Work paused at `deliver / confirm`."""
    wio.fixture("config/rich")
    wio.put(".agents/wio/config.toml", _CONFIG)
    wio.put(".agents/wio/works/sample/README.md", _WORK)
    wio.commit(
        "feat: complete work stage\n\n"
        "Wio-Work: aaa111\n"
        "Wio-Action: deliver\n"
        "Wio-Stage: work"
    )


@pytest.mark.channels(Channel.CLI)
def test_wio_next_bypasses_human_gate_and_resurfaces_when_unset(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-2: `wio next` advances under WIO_AUTO and resurfaces confirm when unset."""
    # Given a repository with a Work stopped at a judge = "human" gate
    _setup_human_gate_repo(wio)
    before_files = wio.fingerprint(".")
    wio_home = Path(sandbox.env["WIO_HOME"])

    # When wio next runs with WIO_AUTO unset, then enabled, then unset again
    manual_before = wio.run(["next", "--json"])
    sandbox.env["WIO_AUTO"] = "true"
    auto_one = wio.run(["next", "aaa111", "--json"])
    auto_list = wio.run(["next", "--json"])
    sandbox.env.pop("WIO_AUTO")
    manual_after = wio.run(["next", "--json"])
    after_files = wio.fingerprint(".")

    # Then WIO_AUTO advances past confirm without mutating git/log, and
    # unsetting WIO_AUTO resurfaces confirm
    assert manual_before.exit_code == 0
    assert json.loads(manual_before.stdout)[0]["stage"] == "confirm"
    assert json.loads(manual_before.stdout)[0]["judge"] == "human"

    assert auto_one.exit_code == 0
    assert json.loads(auto_one.stdout)["status"] == "done"
    assert auto_list.exit_code == 0
    assert json.loads(auto_list.stdout) == []

    assert manual_after.exit_code == 0
    assert json.loads(manual_after.stdout)[0]["stage"] == "confirm"
    assert after_files == before_files
    assert not wio_home.exists()


@pytest.mark.channels(Channel.CLI)
def test_wio_next_rejects_invalid_wio_auto_with_exit_2(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-1: invalid WIO_AUTO exits 2 with empty stdout on wio next."""
    # Given a repository with an invalid WIO_AUTO value
    _setup_human_gate_repo(wio)
    sandbox.env["WIO_AUTO"] = "maybe"

    # When wio next runs
    result = wio.run(["next"])

    # Then it exits 2 with empty stdout and names WIO_AUTO on stderr
    assert result.exit_code == 2
    assert result.stdout == ""
    assert "WIO_AUTO" in result.stderr
