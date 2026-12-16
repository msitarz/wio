# SPDX-License-Identifier: Apache-2.0
"""Acceptance test stubs for `[bundle.harnesses.<name>]` config validation (AC-1)."""

from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio

_CONFIG = ".agents/wio/config.toml"
_PENDING = "Pending bundle.harnesses validation implementation (8wg0g9)."


@pytest.mark.skip(reason=_PENDING)
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_valid_per_harness_bundle_thresholds_pass_check(wio: Wio) -> None:
    """AC-1: built-in and custom per-harness overrides pass `wio config check`."""
    # Given a config with built-in and custom per-harness size thresholds
    wio.fixture("config/rich")
    wio.put(
        _CONFIG,
        (
            b"[bundle.harnesses.antigravity]\nsize_threshold = 8192\n"
            b"[bundle.harnesses.codex]\nsize_threshold = 0\n"
            b"[bundle.harnesses.claude-code]\nsize_threshold = -1\n"
            b'[log.harnesses.custom]\nsession = ["CUSTOM_SESSION"]\n'
            b"[bundle.harnesses.custom]\n"
        ),
    )

    # When the config is checked
    checked = wio.run(["config", "check"])

    # Then validation succeeds with exit code 0
    assert checked.exit_code == 0


@pytest.mark.skip(reason=_PENDING)
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
@pytest.mark.parametrize(
    ("toml_text", "expected_path"),
    [
        (
            "[bundle.harnesses.antigravity]\nsize_threshold = true\n",
            "bundle.harnesses.antigravity.size_threshold",
        ),
        (
            '[bundle.harnesses.antigravity]\nsize_threshold = "big"\n',
            "bundle.harnesses.antigravity.size_threshold",
        ),
        (
            "[bundle.harnesses.unknown_tool]\nsize_threshold = 2048\n",
            "bundle.harnesses",
        ),
    ],
    ids=["bool-value", "string-value", "unknown-harness"],
)
def test_invalid_value_or_unknown_bundle_harness_fails_check(
    wio: Wio, toml_text: str, expected_path: str
) -> None:
    """AC-1: non-int values and unknown harness names fail `wio config check`."""
    # Given a config with one invalid bundle.harnesses setting
    wio.fixture("config/rich")
    wio.put(_CONFIG, toml_text.encode())

    # When the config is checked
    checked = wio.run(["config", "check"])

    # Then it exits 1 and names the offending key path
    assert checked.exit_code == 1
    assert any(expected_path in line for line in checked.lines)
