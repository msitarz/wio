# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for `wio context` auto-delivery and warnings (AC-3, AC-5)."""

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel
from tests.acceptance.context.test_stage_entry import read_events
from tests.sandbox import unreadable

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio
    from tests.sandbox import Sandbox

_ARGS = ["context", "k3m9xq", "deliver", "implementation"]
_CONFIG = ".agents/wio/config.toml"


def _setup_harness(
    wio: Wio,
    sandbox: Sandbox,
    header: bytes = b"[bundle]\nsize_threshold = 1\n",
) -> tuple[Path, Path]:
    """Install the context fixture with an active antigravity session and temp dirs."""
    wio.fixture("context/unreadable")
    if header:
        wio.put(_CONFIG, header + wio.read(_CONFIG))
    log_home = sandbox.root.parent / "wio-home"
    temp_dir = sandbox.root.parent / "temp"
    sandbox.env["WIO_HOME"] = str(log_home)
    sandbox.env["ANTIGRAVITY_CONVERSATION_ID"] = "conv-1"
    sandbox.env["TMPDIR"] = str(temp_dir)
    return log_home, temp_dir


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_harness_session_auto_delivers_oversized_bundle_to_temp_file(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-3: harness runs above `auto_threshold` write to `$TMPDIR` and log once."""
    # Given an active harness session, small threshold, isolated WIO_HOME, and TMPDIR
    log_home, temp_dir = _setup_harness(wio, sandbox)

    # When `wio context` runs without `--output` or `--inline`
    result = wio.run(_ARGS)
    repeated = wio.run(_ARGS)

    # Then it prints the temp path, writes the file, emits exact note, and logs twice
    assert result.exit_code == 0
    written = Path(result.stdout.strip())
    assert result.stdout == f"{written}\n"
    assert written.is_file()
    assert written.parent.parent == temp_dir / "wio"
    assert "Bundle body size" not in result.stderr
    expected_note = (
        f"note: wrote {len(written.read_bytes())} bytes to {written} "
        "(pass --inline for stdout).\n"
    )
    assert result.stderr == expected_note
    assert (repeated.exit_code, repeated.stdout, repeated.stderr) == (
        0,
        result.stdout,
        expected_note,
    )
    events = read_events(log_home)
    assert [event["type"] for event in events] == ["context", "context"]


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_harness_session_delivers_inline_at_or_below_threshold(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-3: harness runs at or below threshold print inline without `--inline`."""
    # Given an active harness whose per-harness threshold exceeds the bundle size
    header = (
        b"[bundle]\nsize_threshold = 1\n"
        b"[bundle.harnesses.antigravity]\nsize_threshold = 200000\n"
    )
    log_home, temp_dir = _setup_harness(wio, sandbox, header)

    # When `wio context` runs without `--output` or `--inline`
    result = wio.run(_ARGS)

    # Then the bundle prints inline, no temp file is created, and one event is logged
    assert result.exit_code == 0
    assert "bundle:" in result.stdout
    assert result.stderr == ""
    assert not temp_dir.exists()
    (event,) = read_events(log_home)
    assert event["type"] == "context"


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_harness_session_delivers_inline_with_inline_flag(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-3: `--inline` forces stdout even above threshold and logs one event."""
    # Given an active harness session and an oversized bundle forced inline
    log_home, temp_dir = _setup_harness(wio, sandbox)

    # When `wio context` runs with `--inline`
    result = wio.run([*_ARGS, "--inline"])

    # Then stdout has the bundle, no temp file exists, size_warning emits, and 1 event
    assert result.exit_code == 0
    assert "bundle:" in result.stdout
    assert not temp_dir.exists()
    assert "warning: Bundle body size (bytes):" in result.stderr
    (event,) = read_events(log_home)
    assert event["type"] == "context"


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_exclusive_flags_and_write_failures_exit_two_without_event(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-3: invalid flags, bad path, and unwritable TMPDIR exit 2 with no log."""
    # Given an active harness with small threshold, isolated WIO_HOME, and closed TMPDIR
    log_home, closed_tmp = _setup_harness(wio, sandbox)
    closed_tmp.mkdir()

    # When mutually exclusive flags, empty/unwritable paths, or auto-delivery fail
    exclusive = wio.run([*_ARGS, "--output", "--inline"])
    empty_path = wio.run([*_ARGS, "--output", ""])
    unwritable = wio.run([*_ARGS, "--output", "."])
    with unreadable(closed_tmp):
        bad_tmp = wio.run(_ARGS)

    # Then all exit 2 with empty stdout, error diagnostics, and zero logged events
    for res in (exclusive, empty_path, unwritable, bad_tmp):
        assert (res.exit_code, res.stdout) == (2, "")
    assert unwritable.stderr.startswith("error: ")
    assert bad_tmp.stderr.startswith("error: ")
    assert "$TMPDIR" in bad_tmp.stderr
    assert "note: wrote" not in unwritable.stderr
    assert "note: wrote" not in bad_tmp.stderr
    assert read_events(log_home) == []


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_harness_bare_and_explicit_output_omit_spill_note(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-3: bare and explicit `--output` emit no spill note even in a harness."""
    # Given an active harness above threshold with a stage outside the pipeline
    wio.fixture("context/pipeline")
    wio.put(_CONFIG, b"[bundle]\nsize_threshold = 1\n" + wio.read(_CONFIG))
    sandbox.env["WIO_HOME"] = str(sandbox.root.parent / "wio-home")
    sandbox.env["ANTIGRAVITY_CONVERSATION_ID"] = "conv-1"
    sandbox.env["TMPDIR"] = str(sandbox.root.parent / "temp")
    args = ["context", "a1b2c3", "deliver", "define"]

    # When bare `--output` and explicit `--output inside.md` run
    bare = wio.run([*args, "--output"])
    explicit = wio.run([*args, "--output", "inside.md"])

    # Then stdout holds only the path, no spill note emits, and warnings stay ordered
    assert bare.exit_code == 0
    assert bare.stdout == f"{Path(bare.stdout.strip())}\n"
    assert bare.stderr.splitlines() == [
        "warning: The stage `define` is not in the `deliver` pipeline of `a1b2c3`.",
    ]
    assert (explicit.exit_code, explicit.stdout) == (0, "inside.md\n")
    assert explicit.stderr.splitlines() == [
        "warning: The stage `define` is not in the `deliver` pipeline of `a1b2c3`.",
        "warning: The uncommitted bundle can be committed by mistake.",
    ]


@pytest.mark.channels(Channel.IN_PROCESS)
def test_auto_spill_note_preserves_warning_order_on_gate_stage(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-3: auto-spill note appears after compiler/lock warnings, before gate ones."""
    # Given an auto-spilled gate stage with compiler, lockfile, and gate-read warnings
    from tests.acceptance.drivers.in_process import gate_port_states

    wio.fixture("context/pipeline")
    cfg = wio.read(_CONFIG) + b"\n[stages.review]\ngoal = 'Review'\ngate = true\n"
    wio.put(_CONFIG, b"[bundle]\nsize_threshold = 1\n" + cfg)
    assert wio.run(["lock"]).exit_code == 0
    wio.put(".agents/wio/config.toml", wio.read(_CONFIG) + b"\n# drift\n")
    sandbox.env["WIO_HOME"] = str(sandbox.root.parent / "wio-home")
    sandbox.env["ANTIGRAVITY_CONVERSATION_ID"] = "conv-1"
    sandbox.env["TMPDIR"] = str(sandbox.root.parent / "temp")

    # When `wio context` runs on a gate stage not in the pipeline with failing history
    with gate_port_states(commits=ValueError("bad history"), dirty=True):
        result = wio.run(["context", "a1b2c3", "deliver", "review"])

    # Then stderr orders compiler, lockfile, spill note, then gate-read warnings
    assert result.exit_code == 0
    written = Path(result.stdout.strip())
    assert result.stdout == f"{written}\n"
    lines = result.stderr.splitlines()
    assert len(lines) == 4
    assert lines[0] == (
        "warning: The stage `review` is not in the `deliver` pipeline of `a1b2c3`."
    )
    assert "Lockfile" in lines[1]
    assert lines[2] == (
        f"note: wrote {len(written.read_bytes())} bytes to {written} "
        "(pass --inline for stdout)."
    )
    assert lines[3] == "warning: could not read gate start commit: bad history"


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_file_delivery_suppresses_size_warning_while_preserving_other_warnings(
    wio: Wio,
) -> None:
    """AC-5: file delivery omits `size_warning` while keeping other warnings ordered."""
    # Given a stage outside the pipeline, a small threshold, and an inside path
    wio.fixture("context/pipeline")
    wio.put(_CONFIG, b"[bundle]\nsize_threshold = 1\n" + wio.read(_CONFIG))

    # When the bundle is delivered to a path inside the repository
    result = wio.run(
        ["context", "a1b2c3", "deliver", "define", "--output", "inside.md"]
    )

    # Then compiler and worktree warnings stay ordered with no size_warning
    assert (result.exit_code, result.stdout) == (0, "inside.md\n")
    assert result.stderr.splitlines() == [
        "warning: The stage `define` is not in the `deliver` pipeline of `a1b2c3`.",
        "warning: The uncommitted bundle can be committed by mistake.",
    ]


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_inline_delivery_warns_only_above_explicit_threshold(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-5: unconfigured harness `--inline` runs emit no `size_warning`."""
    # Given an active harness session with no configured threshold
    _setup_harness(wio, sandbox, header=b"")

    # When `wio context` runs inline
    result = wio.run([*_ARGS, "--inline"])

    # Then it prints inline with no size_warning on stderr
    assert result.exit_code == 0
    assert result.stderr == ""
