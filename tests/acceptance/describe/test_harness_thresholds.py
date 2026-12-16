# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for `wio describe` per-harness thresholds (AC-2, 4, 6)."""

import json
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio
    from tests.sandbox import Sandbox

_CONFIG = ".agents/wio/config.toml"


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
    assert written.suffix == ".json"
    assert json.loads(written.read_text(encoding="utf-8"))["name"] == "config"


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


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_reflects_auto_delivery_and_per_harness_thresholds(wio: Wio) -> None:
    """AC-6: `wio describe` documents `--inline` and `[bundle.harnesses.<name>]`."""
    # Given no setup

    # When `wio describe` runs in text and JSON for context, config, describe, example
    commands = (
        ["describe", "context"],
        ["describe", "context", "--json"],
        ["describe", "config"],
        ["describe", "config", "--json"],
        ["describe", "describe"],
        ["describe", "describe", "--json"],
        ["describe", "context", "--example"],
        ["describe", "context", "--example", "--json"],
    )
    results = [wio.run(args) for args in commands]

    # Then text and JSON outputs all exit 0 and reflect AC-6 semantics
    assert all(res.exit_code == 0 for res in results)
    ctx_t, ctx_j, cfg_t, cfg_j, desc_t, desc_j, ex_t, ex_j = results
    assert "[--output [<path>] | --inline]" in ctx_t.stdout
    assert "bundle.harnesses.<name>.size_threshold" in ctx_t.stdout
    assert (
        "[--output [<path>] | --inline]"
        in json.loads(ctx_j.stdout)["forms"][0]["usage"]
    )
    assert any("TMPDIR" in inv for inv in json.loads(ctx_j.stdout)["invariants"])
    assert "bundle.harnesses.<name>.size_threshold" in cfg_t.stdout
    assert "inline-only" in cfg_t.stdout
    assert "bundle.harnesses.<name>.size_threshold" in cfg_j.stdout
    assert "inline-only" in cfg_j.stdout
    assert "bundle.harnesses.<name>.size_threshold" in desc_t.stdout
    assert "bundle.harnesses.<name>.size_threshold" in desc_j.stdout
    assert "--inline" in ex_t.stdout
    assert any(
        "--inline" in cmd for cmd in json.loads(ex_j.stdout)["examples"][0]["commands"]
    )
