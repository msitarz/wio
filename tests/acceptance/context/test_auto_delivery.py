# SPDX-License-Identifier: Apache-2.0
"""Acceptance test stubs for `wio context` auto-delivery and warnings (AC-3, AC-5)."""

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio
    from tests.sandbox import Sandbox

_ARGS = ["context", "k3m9xq", "deliver", "implementation"]
_CONFIG = ".agents/wio/config.toml"
_PENDING = "Pending wio context auto-delivery implementation (8wg0g9)."


@pytest.mark.skip(reason=_PENDING)
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_harness_session_auto_delivers_oversized_bundle_to_temp_file(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-3: harness runs above `auto_threshold` write to `$TMPDIR` and log once."""
    # Given an active harness session, small threshold, and external TMPDIR
    wio.fixture("context/unreadable")
    wio.put(_CONFIG, b"[bundle]\nsize_threshold = 1\n" + wio.read(_CONFIG))
    sandbox.env["ANTIGRAVITY_CONVERSATION_ID"] = "conv-1"
    sandbox.env["TMPDIR"] = str(sandbox.root.parent / "temp")

    # When `wio context` runs without `--output` or `--inline`
    result = wio.run(_ARGS)

    # Then it prints the temp bundle path, writes the bundle, and omits size_warning
    assert result.exit_code == 0
    written = Path(result.stdout.strip())
    assert result.stdout == f"{written}\n"
    assert written.is_file()
    assert "Bundle body size" not in result.stderr


@pytest.mark.skip(reason=_PENDING)
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_harness_session_delivers_inline_below_threshold_or_with_inline_flag(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-3: harness runs at or below threshold, or with `--inline`, print inline."""
    # Given an active harness session and an oversized bundle forced inline
    wio.fixture("context/unreadable")
    wio.put(_CONFIG, b"[bundle]\nsize_threshold = 1\n" + wio.read(_CONFIG))
    sandbox.env["ANTIGRAVITY_CONVERSATION_ID"] = "conv-1"
    temp_dir = sandbox.root.parent / "temp"
    sandbox.env["TMPDIR"] = str(temp_dir)

    # When `wio context` runs with `--inline`
    result = wio.run([*_ARGS, "--inline"])

    # Then the bundle prints inline, no temp file is created, and size_warning emits
    assert result.exit_code == 0
    assert "bundle:" in result.stdout
    assert not temp_dir.exists()
    assert "warning: Bundle body size (bytes):" in result.stderr


@pytest.mark.skip(reason=_PENDING)
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_exclusive_flags_and_write_failures_exit_two_without_event(
    wio: Wio,
) -> None:
    """AC-3: `--output` + `--inline`, `--output ''`, and write errors exit 2."""
    # Given a valid context repository
    wio.fixture("context/unreadable")

    # When mutually exclusive flags or an unwritable destination are passed
    exclusive = wio.run([*_ARGS, "--output", "--inline"])
    empty_path = wio.run([*_ARGS, "--output", ""])
    unwritable = wio.run([*_ARGS, "--output", "."])

    # Then all exit 2 with empty stdout
    assert (exclusive.exit_code, exclusive.stdout) == (2, "")
    assert (empty_path.exit_code, empty_path.stdout) == (2, "")
    assert (unwritable.exit_code, unwritable.stdout) == (2, "")


@pytest.mark.skip(reason=_PENDING)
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


@pytest.mark.skip(reason=_PENDING)
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_inline_delivery_warns_only_above_explicit_threshold(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-5: unconfigured harness `--inline` runs emit no `size_warning`."""
    # Given an active harness session with no configured threshold
    wio.fixture("context/unreadable")
    sandbox.env["ANTIGRAVITY_CONVERSATION_ID"] = "conv-1"

    # When `wio context` runs inline
    result = wio.run([*_ARGS, "--inline"])

    # Then it prints inline with no size_warning on stderr
    assert result.exit_code == 0
    assert result.stderr == ""
