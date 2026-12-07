# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.init` CLI spec, minimal config, and `InitCommand`."""

import io
from argparse import ArgumentParser, Namespace
from typing import TYPE_CHECKING

import pytest

from tests.unit.config.fakes import load_text
from tests.unit.fakes import ROOT, FakeRepository, FakeStdio, MemoryFileSystem
from wio.cli.table import COMMANDS
from wio.describe import describe_command
from wio.errors import WioError
from wio.formats import decode_toml
from wio.init import CONFIG_PATH, InitCommand, InitSpec, describe, minimal_config
from wio.io.adapters import GitRepository, LocalFileSystem

if TYPE_CHECKING:
    from pathlib import Path


def test_describe_returns_init_spec_with_no_flags() -> None:
    """`describe()` returns `InitSpec` whose parser rejects unsupported options."""
    # Given the `wio.init` command descriptor and an empty subparser
    spec = describe()
    parser = ArgumentParser(prog="wio init")

    # When `configure` attaches options to the parser
    spec.configure(parser)

    # Then the spec is named `init` and rejects unsupported flags like `--force`
    assert isinstance(spec, InitSpec)
    assert spec.name == "init"
    assert spec.help
    for flag in ("--migrate", "--force", "--json"):
        with pytest.raises(SystemExit) as exit_info:
            parser.parse_args([flag])
        assert exit_info.value.code == 2


def test_init_is_wired_in_cli_table_and_describe_registry() -> None:
    """AC-3: `init` entry in `COMMANDS` wires `InitCommand` and is described."""
    # Given the CLI command table entry for `init`
    (entry,) = (item for item in COMMANDS if item.package == "init")

    # When its spec is described, its command is wired, and `describe_command` runs
    spec = entry.describe()
    command = entry.wire()
    description = describe_command("init")

    # Then the spec, wired `InitCommand`, and offline description match AC-3
    assert isinstance(spec, InitSpec)
    assert isinstance(command, InitCommand)
    assert isinstance(command.repository, GitRepository)
    assert isinstance(command.files, LocalFileSystem)
    assert description.name == "init"
    assert any(form.usage == "wio init" for form in description.forms)
    assert any("Never overwrites" in inv for inv in description.invariants)


def test_minimal_config_is_deterministic_with_lf_and_single_newline() -> None:
    """AC-1: `minimal_config()` is deterministic with LF and one trailing newline."""
    # Given repeated calls to `minimal_config`

    # When `minimal_config` runs twice and is decoded as TOML
    first = minimal_config()
    second = minimal_config()
    parsed = decode_toml(first)

    # Then both outputs are byte-identical UTF-8, LF-only, ending in one newline
    assert first == second
    assert first.encode("utf-8") == second.encode("utf-8")
    assert "\r" not in first
    assert first.endswith("\n")
    assert not first.endswith("\n\n")
    assert sorted(parsed) == ["actions", "stages", "works"]
    assert parsed["works"] == {
        "defaults": {"actions": {"deliver": ["implement", "review"]}}
    }


def test_minimal_config_passes_config_check_with_zero_diagnostics() -> None:
    """AC-1: generated config passes `load_config` with zero diagnostics."""
    # Given `minimal_config()` text in an in-memory repository
    text = minimal_config()

    # When `load_config` checks the generated config with all default checks
    loaded = load_text(text)

    # Then it loads cleanly with zero diagnostics and declares A-1 workflow items
    assert loaded.diagnostics == ()
    assert loaded.config is not None
    assert "deliver" in loaded.config.actions
    assert loaded.config.actions["deliver"].description
    implement = loaded.config.stages["implement"]
    review = loaded.config.stages["review"]
    assert implement.goal
    assert review.gate is True
    assert review.session == "fresh"
    assert review.goal
    assert loaded.config.works.defaults.actions["deliver"] == ("implement", "review")


def test_init_command_writes_minimal_config_and_prints_confirmation() -> None:
    """AC-1: `InitCommand` writes `.agents/wio/config.toml` and prints confirmation."""
    # Given an initialized repository with no `.agents/wio/config.toml`
    files = MemoryFileSystem()
    out, err = io.StringIO(), io.StringIO()
    stdio = FakeStdio(stdout=out, stderr=err)
    command = InitCommand(FakeRepository(), files)

    # When `InitCommand.run` executes
    code = command.run(Namespace(), stdio)

    # Then it returns 0, writes minimal_config, and prints one line naming the path
    assert code == 0
    assert files.files[ROOT / CONFIG_PATH] == minimal_config()
    stdout = out.getvalue()
    assert CONFIG_PATH in stdout
    assert stdout.endswith("\n")
    assert stdout.count("\n") == 1
    assert err.getvalue() == ""


@pytest.mark.parametrize(
    ("existing_files", "existing_links"),
    [
        pytest.param({ROOT / CONFIG_PATH: "# existing\n"}, set(), id="regular-file"),
        pytest.param(
            {ROOT / CONFIG_PATH / "nested.toml": "x\n"}, set(), id="directory"
        ),
        pytest.param(
            {ROOT / CONFIG_PATH: "# linked\n"},
            {ROOT / CONFIG_PATH},
            id="valid-symlink",
        ),
        pytest.param({}, {ROOT / CONFIG_PATH}, id="broken-symlink"),
    ],
)
def test_init_command_refuses_existing_file_dir_or_symlink(
    existing_files: dict[Path, str], existing_links: set[Path]
) -> None:
    """AC-2: `InitCommand` raises `WioError` when `.agents/wio/config.toml` exists."""
    # Given `.agents/wio/config.toml` already present as file, dir, or symlink
    snapshot = dict(existing_files)
    files = MemoryFileSystem(files=dict(existing_files), links=set(existing_links))
    out = io.StringIO()
    stdio = FakeStdio(stdout=out)
    command = InitCommand(FakeRepository(), files)

    # When `InitCommand.run` executes
    with pytest.raises(WioError, match=r"\.agents/wio/config\.toml"):
        command.run(Namespace(), stdio)

    # Then it leaves existing paths untouched and writes nothing to stdout
    assert files.files == snapshot
    assert files.links == existing_links
    assert out.getvalue() == ""


def test_init_command_refuses_outside_git_repository() -> None:
    """AC-2: `InitCommand` raises `WioError` outside a git repository."""
    # Given a Repository whose root() raises RuntimeError
    files = MemoryFileSystem()
    out = io.StringIO()
    stdio = FakeStdio(stdout=out)
    command = InitCommand(
        FakeRepository(top=None, message="not inside a git repository: /tmp/other"),
        files,
    )

    # When `InitCommand.run` executes
    with pytest.raises(WioError, match="not inside a git repository"):
        command.run(Namespace(), stdio)

    # Then it writes no files and produces no stdout
    assert files.files == {}
    assert out.getvalue() == ""
