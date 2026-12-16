# SPDX-License-Identifier: Apache-2.0
"""Acceptance test stubs for `wio describe` per-harness thresholds (AC-2, 4, 6)."""

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio
    from tests.sandbox import Sandbox

_CONFIG = ".agents/wio/config.toml"
_PENDING = "Pending wio describe per-harness threshold implementation (8wg0g9)."


@pytest.mark.skip(reason=_PENDING)
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_honors_per_harness_and_ambiguous_thresholds(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-4: per-harness overrides apply to both text and `--json` descriptions."""
    # Given a repo where antigravity sets a high limit and codex sets a low limit
    wio.fixture("config/rich")
    wio.put(
        _CONFIG,
        (
            b"[bundle]\nsize_threshold = 100\n"
            b"[bundle.harnesses.antigravity]\nsize_threshold = 200000\n"
            b"[bundle.harnesses.codex]\nsize_threshold = 10\n"
        ),
    )
    sandbox.env["TMPDIR"] = str(sandbox.root.parent / "temp")
    sandbox.env["ANTIGRAVITY_CONVERSATION_ID"] = "conv-1"

    # When describe runs under antigravity alone and then ambiguously with codex
    inline_text = wio.run(["describe", "config"])
    sandbox.env["CODEX_THREAD_ID"] = "codex-1"
    file_json = wio.run(["describe", "config", "--json"])

    # Then antigravity prints inline while the ambiguous minimum redirects to temp
    assert inline_text.exit_code == 0
    assert "wio config" in inline_text.stdout
    assert file_json.exit_code == 0
    written = Path(file_json.stdout.strip())
    assert written.is_file()


@pytest.mark.skip(reason=_PENDING)
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_falls_back_best_effort_without_stderr_warnings(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-2: invalid harness overrides and prefer_harness fall back silently."""
    # Given a config with malformed per-harness fields and an unknown env override
    wio.fixture("config/rich")
    wio.put(
        _CONFIG,
        (
            b"[bundle.harnesses.antigravity]\nsize_threshold = 'bad'\n"
            b"[log]\nprefer_harness = 42\n"
        ),
    )
    sandbox.env["ANTIGRAVITY_CONVERSATION_ID"] = "conv-1"
    sandbox.env["WIO_PREFER_HARNESS"] = "unknown_tool"
    sandbox.env["TMPDIR"] = str(sandbox.root.parent / "temp")

    # When `wio describe` runs
    result = wio.run(["describe", "config"])

    # Then it succeeds without emitting config errors or preference warnings
    assert result.exit_code == 0
    assert result.stderr == ""


@pytest.mark.skip(reason=_PENDING)
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_reflects_auto_delivery_and_per_harness_thresholds(wio: Wio) -> None:
    """AC-6: `wio describe` documents `--inline` and `[bundle.harnesses.<name>]`."""
    # Given `wio describe` outputs in text and JSON for context, config, and describe
    context_text = wio.run(["describe", "context"])
    context_json = wio.run(["describe", "context", "--json"])
    config_text = wio.run(["describe", "config"])
    describe_text = wio.run(["describe", "describe"])
    context_example = wio.run(["describe", "context", "--example"])

    # When their descriptions are inspected
    outputs = (context_text, context_json, config_text, describe_text, context_example)

    # Then all exit 0 and document `--inline` and `bundle.harnesses.<name>`
    assert all(res.exit_code == 0 for res in outputs)
    assert "[--output [<path>] | --inline]" in context_text.stdout
    assert "--inline" in context_json.stdout
    assert "bundle.harnesses.<name>.size_threshold" in config_text.stdout
    assert "bundle.harnesses" in describe_text.stdout
    assert "--inline" in context_example.stdout
