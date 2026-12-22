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
    assert inline_text.stderr == ""
    assert "wio config" in inline_text.stdout
    assert file_json.exit_code == 0
    written = Path(file_json.stdout.strip())
    assert file_json.stdout == f"{written}\n"
    assert written.is_file()
    assert written.suffix == ".json"
    assert file_json.stderr == (
        f"note: wrote {len(written.read_bytes())} bytes to {written} "
        "(pass --inline for stdout).\n"
    )
    assert json.loads(written.read_text(encoding="utf-8"))["name"] == "config"


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_uses_top_level_custom_harness_and_ignores_legacy_log_keys(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-5: top-level custom harness drives auto-spill; legacy [log] keys do not."""
    # Given top-level custom harness with prefer_harness and 100-byte threshold
    wio.fixture("config/rich")
    wio.put(
        _CONFIG,
        (
            b'[harnesses.custom]\nsession = ["CUSTOM_SID"]\n'
            b'prefer_harness = ["custom", "codex"]\n'
            b"[bundle.harnesses.custom]\nsize_threshold = 100\n"
        ),
    )
    sandbox.env["TMPDIR"] = str(sandbox.root.parent / "temp")
    sandbox.env["CUSTOM_SID"] = "custom-1"
    sandbox.env["CODEX_THREAD_ID"] = "codex-1"

    # When `wio describe config` runs with promoted top-level keys
    promoted = wio.run(["describe", "config"])

    # Then custom's 100-byte threshold spills to temp with note on stderr
    assert promoted.exit_code == 0
    written = Path(promoted.stdout.strip())
    assert promoted.stdout == f"{written}\n"
    assert written.is_file()
    assert promoted.stderr == (
        f"note: wrote {len(written.read_bytes())} bytes to {written} "
        "(pass --inline for stdout).\n"
    )

    # Given config containing only legacy [log.harnesses.custom] and prefer_harness
    wio.put(
        _CONFIG,
        (
            b'[log.harnesses.custom]\nsession = ["CUSTOM_SID"]\n'
            b'[log]\nprefer_harness = ["custom"]\n'
        ),
    )
    del sandbox.env["CODEX_THREAD_ID"]

    # When `wio describe config` runs with only CUSTOM_SID set
    legacy = wio.run(["describe", "config"])

    # Then removed [log] keys are ignored and output stays inline
    assert legacy.exit_code == 0
    assert legacy.stderr == ""
    assert "wio config" in legacy.stdout


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_falls_back_best_effort_without_stderr_warnings(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-2: invalid harness overrides and prefer_harness emit only spill note."""
    # Given a config with malformed per-harness fields and an unknown env override
    wio.fixture("config/rich")
    wio.put(
        _CONFIG,
        (
            b"prefer_harness = 42\n"
            b"[bundle.harnesses.antigravity]\nsize_threshold = 'bad'\n"
        ),
    )
    sandbox.env["ANTIGRAVITY_CONVERSATION_ID"] = "conv-1"
    sandbox.env["WIO_PREFER_HARNESS"] = "unknown_tool"
    sandbox.env["TMPDIR"] = str(sandbox.root.parent / "temp")

    # When `wio describe` runs
    result = wio.run(["describe", "config"])

    # Then it exits 0 with no warning/error lines and only the spill note
    assert result.exit_code == 0
    written = Path(result.stdout.strip())
    assert result.stdout == f"{written}\n"
    assert "warning:" not in result.stderr
    assert "error:" not in result.stderr
    assert result.stderr == (
        f"note: wrote {len(written.read_bytes())} bytes to {written} "
        "(pass --inline for stdout).\n"
    )


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_auto_spill_note_and_silent_modes(wio: Wio, sandbox: Sandbox) -> None:
    """AC-2: text spill emits deterministic note; flags and failures omit it."""
    # Given an active harness session above default 4096 bytes and an isolated TMPDIR
    from tests.sandbox import unreadable

    temp_dir = sandbox.root.parent / "temp"
    sandbox.env["ANTIGRAVITY_CONVERSATION_ID"] = "conv-1"
    sandbox.env["TMPDIR"] = str(temp_dir)
    explicit = sandbox.root.parent / "desc.txt"

    # When auto-spill repeats, bare/explicit --output and --inline run, and TMPDIR fails
    first = wio.run(["describe", "config"])
    second = wio.run(["describe", "config"])
    bare = wio.run(["describe", "config", "--output"])
    named = wio.run(["describe", "config", "--output", str(explicit)])
    inline = wio.run(["describe", "config", "--inline"])
    with unreadable(temp_dir):
        failed = wio.run(["describe", "config"])
    del sandbox.env["ANTIGRAVITY_CONVERSATION_ID"]
    human = wio.run(["describe", "config"])

    # Then auto-spill is deterministic with exact note; all others emit no spill note
    written = Path(first.stdout.strip())
    expected_note = (
        f"note: wrote {len(written.read_bytes())} bytes to {written} "
        "(pass --inline for stdout).\n"
    )
    assert (first.exit_code, first.stdout, first.stderr) == (
        0,
        f"{written}\n",
        expected_note,
    )
    assert (second.exit_code, second.stdout, second.stderr) == (
        0,
        first.stdout,
        first.stderr,
    )
    assert (bare.exit_code, bare.stdout, bare.stderr) == (0, f"{written}\n", "")
    assert (named.exit_code, named.stdout, named.stderr) == (0, f"{explicit}\n", "")
    assert (inline.exit_code, inline.stderr) == (0, "")
    assert (human.exit_code, human.stderr) == (0, "")
    assert (failed.exit_code, failed.stdout) == (2, "")
    assert failed.stderr.startswith("error: ")
    assert "note: wrote" not in failed.stderr


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_reflects_auto_delivery_and_per_harness_thresholds(wio: Wio) -> None:
    """AC-6: `wio describe` documents `--inline` and `[bundle.harnesses.<name>]`."""
    # Given no setup

    # When `wio describe` runs in text and JSON for engine, context, config, describe
    commands = (
        ["describe"],
        ["describe", "--json"],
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

    # Then text and JSON outputs all exit 0 and reflect AC-4 and AC-6 semantics
    assert all(res.exit_code == 0 for res in results)
    eng_t, eng_j, ctx_t, ctx_j, cfg_t, cfg_j, desc_t, desc_j, ex_t, ex_j = results
    for text in (eng_t.stdout, eng_j.stdout, ctx_t.stdout, desc_t.stdout):
        assert "note:" in text
        assert "--inline" in text
        assert "omit the note" in text
    assert "note:" in " ".join(json.loads(ctx_j.stdout)["invariants"])
    assert "omit the note" in " ".join(json.loads(ctx_j.stdout)["invariants"])
    assert "note:" in " ".join(json.loads(desc_j.stdout)["invariants"])
    assert "omit the note" in " ".join(json.loads(desc_j.stdout)["invariants"])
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
