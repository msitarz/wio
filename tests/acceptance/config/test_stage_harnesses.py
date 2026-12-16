# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for `[stages.<name>.harnesses.<name>]` and `next_metadata`."""

from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio

_CONFIG = ".agents/wio/config.toml"


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_valid_stage_next_metadata_and_harness_overrides_load_and_show(
    wio: Wio,
) -> None:
    """AC-1: stage `next_metadata` and per-harness overrides pass check and show."""
    # Given a config with stage-level and codex-level session and next_metadata
    wio.fixture("config/rich")
    wio.put(
        _CONFIG,
        wio.read(_CONFIG)
        + (
            b"\n[stages.docs-review]\n"
            b'goal = "Review docs."\n'
            b'session = "fresh"\n'
            b'next_metadata = "model=flash; read-only"\n'
            b"[stages.docs-review.harnesses.codex]\n"
            b'session = "any"\n'
            b'next_metadata = "model=luna; effort=low"\n'
        ),
    )

    # When the config is checked and `stages.docs-review` is shown
    checked = wio.run(["config", "check"])
    shown = wio.run(["config", "show", "stages.docs-review"])

    # Then validation exits 0 and shows the configured stage and codex overrides
    assert checked.exit_code == 0
    assert shown.exit_code == 0
    assert 'stages.docs-review.next_metadata = "model=flash; read-only"  # file' in (
        shown.lines
    )
    assert 'stages.docs-review.harnesses.codex.session = "any"  # file' in shown.lines
    assert (
        'stages.docs-review.harnesses.codex.next_metadata = "model=luna; effort=low"'
        "  # file"
    ) in shown.lines


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_removed_stage_continuable_key_fails_check(wio: Wio) -> None:
    """AC-1: `continuable = false` under `[stages.<name>]` fails `wio config check`."""
    # Given a config setting the removed continuable key on a stage
    wio.fixture("config/rich")
    wio.put(
        _CONFIG,
        wio.read(_CONFIG) + b'\n[stages.extra]\ngoal = "Do."\ncontinuable = false\n',
    )

    # When `wio config check` runs
    checked = wio.run(["config", "check"])

    # Then it exits 1 and reports an unknown key at stages.extra.continuable
    assert checked.exit_code == 1
    assert any(
        "stages.extra.continuable" in line and "unknown key" in line
        for line in checked.lines
    )


@pytest.mark.skip(
    reason="Pending implementation of stage harness config validation (xk2n8n)."
)
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_unknown_stage_harness_key_fails_check(wio: Wio) -> None:
    """AC-2 stub: unknown harness in `[stages.<name>.harnesses.<h>]` fails check."""
    # Given a stage harness override for an unknown harness name
    wio.fixture("config/rich")
    wio.put(
        _CONFIG,
        wio.read(_CONFIG)
        + (
            b"\n[stages.extra]\n"
            b'goal = "Do."\n'
            b"[stages.extra.harnesses.unknown-agent]\n"
            b'next_metadata = "x"\n'
        ),
    )

    # When `wio config check` runs
    checked = wio.run(["config", "check"])

    # Then it exits 1 and names stages.extra.harnesses and unknown-agent
    assert checked.exit_code == 1
    assert any(
        "stages.extra.harnesses" in line and "unknown-agent" in line
        for line in checked.lines
    )


@pytest.mark.skip(
    reason="Pending implementation of stage harness human-gate validation (xk2n8n)."
)
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_human_gate_rejects_harness_fresh_session_and_allows_empty_clear(
    wio: Wio,
) -> None:
    """AC-2 stub: human gate rejects harness `session = "fresh"`; `""` clears."""
    # Given a human gate with codex session = "fresh" and another stage clearing meta
    wio.fixture("config/rich")
    base = wio.read(_CONFIG)
    wio.put(
        _CONFIG,
        base
        + (
            b"\n[stages.confirm-gate]\n"
            b"gate = true\n"
            b'judge = "human"\n'
            b"[stages.confirm-gate.harnesses.codex]\n"
            b'session = "fresh"\n'
        ),
    )

    # When `wio config check` runs on the invalid human gate
    invalid = wio.run(["config", "check"])

    # Then it exits 1 and reports stages.confirm-gate.harnesses.codex.session
    assert invalid.exit_code == 1
    assert any(
        "stages.confirm-gate.harnesses.codex.session" in line for line in invalid.lines
    )

    # Given a valid stage clearing next_metadata with empty string
    wio.put(
        _CONFIG,
        base
        + (
            b"\n[stages.cleared]\n"
            b'goal = "Do."\n'
            b'next_metadata = ""\n'
            b"[stages.cleared.harnesses.codex]\n"
            b'next_metadata = ""\n'
        ),
    )

    # When `wio config check` runs
    valid = wio.run(["config", "check"])

    # Then empty string is permitted
    assert valid.exit_code == 0
