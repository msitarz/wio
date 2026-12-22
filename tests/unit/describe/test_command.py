# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.describe.command`."""

import argparse
import io
import json
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

import pytest

from tests.fakes import FakeEnvironment
from tests.unit.fakes import ROOT, FakeDirectories, FakeRepository, MemoryFileSystem
from wio.describe import DescribeCommand, DescribeServices, describe
from wio.errors import WioError


@dataclass
class _FakeStdio:
    """Minimal in-memory `Stdio` for unit testing `DescribeCommand`."""

    stdin: TextIO
    stdout: TextIO
    stderr: TextIO


def _stdio() -> tuple[_FakeStdio, io.StringIO, io.StringIO]:
    """Build a fresh in-memory `Stdio` with captured stdout and stderr."""
    out = io.StringIO()
    err = io.StringIO()
    return _FakeStdio(io.StringIO(), out, err), out, err


def _parse(argv: list[str]) -> argparse.Namespace:
    """Parse `argv` through `DescribeSpec`."""
    parser = argparse.ArgumentParser(prog="wio describe")
    describe().configure(parser)
    return parser.parse_args(argv)


def test_describe_command_runs_engine_overview_text_and_json() -> None:
    """`DescribeCommand` writes engine overview text or JSON and returns 0."""
    # Given parsed arguments for bare `describe` and `describe --json`
    text_io, text_out, _ = _stdio()
    json_io, json_out, _ = _stdio()
    cmd = DescribeCommand()

    # When run for text and JSON
    text_code = cmd.run(_parse([]), text_io)
    json_code = cmd.run(_parse(["--json"]), json_io)

    # Then both succeed and write valid output
    assert text_code == 0
    assert json_code == 0
    assert "Commands:" in text_out.getvalue()
    assert json.loads(json_out.getvalue())["commands"]


def test_describe_command_runs_single_command_text_and_json() -> None:
    """`DescribeCommand` writes one command's text or JSON and returns 0."""
    # Given parsed arguments for `describe config` and `describe config --json`
    text_io, text_out, _ = _stdio()
    json_io, json_out, _ = _stdio()
    cmd = DescribeCommand()

    # When run for text and JSON
    text_code = cmd.run(_parse(["config"]), text_io)
    json_code = cmd.run(_parse(["config", "--json"]), json_io)

    # Then both succeed and include config details
    assert text_code == 0
    assert json_code == 0
    assert "wio config -" in text_out.getvalue()
    assert json.loads(json_out.getvalue())["name"] == "config"


def test_describe_command_raises_wio_error_on_unknown_command() -> None:
    """`DescribeCommand` raises `WioError` when the command name is unknown."""
    # Given parsed arguments with an unknown command
    args = _parse(["nosuch"])
    fake_io, _, _ = _stdio()

    # When DescribeCommand.run is called
    with pytest.raises(WioError, match="nosuch"):
        DescribeCommand().run(args, fake_io)

    # Then WioError is raised for the CLI dispatcher to exit 2


def test_describe_command_supports_examples_and_delivery_services() -> None:
    """`DescribeCommand` handles `--example`, `--output`, `--inline`, and threshold."""
    # Given DescribeCommand wired with fake DescribeServices in a harness environment
    files = MemoryFileSystem()
    services = DescribeServices(
        repository=FakeRepository(top=None),
        files=files,
        environment=FakeEnvironment(ROOT, {"CLAUDE_CODE_SESSION_ID": "s1"}),
        directories=FakeDirectories(home=Path("/home/wio"), temporary=Path("/tmp")),
    )
    cmd = DescribeCommand(services)
    ex_io, ex_out, _ = _stdio()
    ex_json_io, ex_json_out, _ = _stdio()
    cmd_ex_io, cmd_ex_out, _ = _stdio()
    cmd_ex_json_io, cmd_ex_json_out, _ = _stdio()
    harness_io, harness_out, harness_err = _stdio()
    inline_io, inline_out, inline_err = _stdio()
    out_file_io, out_file_out, out_file_err = _stdio()

    # When running with --example, harness threshold, --inline, and --output
    assert cmd.run(_parse(["--example", "--inline"]), ex_io) == 0
    assert cmd.run(_parse(["--example", "--json", "--inline"]), ex_json_io) == 0
    assert cmd.run(_parse(["init", "--example"]), cmd_ex_io) == 0
    assert cmd.run(_parse(["init", "--example", "--json"]), cmd_ex_json_io) == 0
    assert cmd.run(_parse(["config"]), harness_io) == 0
    assert cmd.run(_parse(["config", "--inline"]), inline_io) == 0
    assert cmd.run(_parse(["init", "--output", "init.txt"]), out_file_io) == 0

    # Then examples appear when requested and delivery targets match the rules
    assert "Examples:" in ex_out.getvalue()
    assert json.loads(ex_json_out.getvalue())["examples"]
    assert "Examples:" in cmd_ex_out.getvalue()
    assert json.loads(cmd_ex_json_out.getvalue())["examples"]
    written_path = harness_out.getvalue().strip()
    assert written_path.startswith("/tmp/wio/describe/config-")
    assert Path(written_path) in files.files
    written_bytes = len(files.files[Path(written_path)].encode("utf-8"))
    assert harness_err.getvalue() == (
        f"note: wrote {written_bytes} bytes to {written_path} "
        "(pass --inline for stdout).\n"
    )
    assert "wio config -" in inline_out.getvalue()
    assert inline_err.getvalue() == ""
    assert out_file_out.getvalue() == "init.txt\n"
    assert out_file_err.getvalue() == ""
    assert Path("init.txt") in files.files


def test_describe_command_without_services_rejects_output_flag() -> None:
    """`DescribeCommand()` without services raises `WioError` on `--output`."""
    # Given DescribeCommand constructed with no DescribeServices
    fake_io, fake_out, _ = _stdio()

    # When run with --output
    with pytest.raises(WioError, match="DescribeServices"):
        DescribeCommand().run(_parse(["--output", "out.txt"]), fake_io)

    # Then WioError is raised without writing stdout
    assert fake_out.getvalue() == ""
