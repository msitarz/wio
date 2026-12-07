# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.init` CLI spec, minimal config, and `InitCommand`."""

from argparse import ArgumentParser

import pytest

from wio.cli.table import COMMANDS
from wio.describe import describe_command
from wio.init import InitCommand, InitSpec, describe
from wio.io.adapters import GitRepository, LocalFileSystem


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
    with pytest.raises(SystemExit) as exit_info:
        parser.parse_args(["--force"])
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


@pytest.mark.skip(reason="Pending implementation stage")
def test_minimal_config_is_deterministic_with_lf_and_single_newline() -> None:
    """AC-1: `minimal_config()` is deterministic with LF and one trailing newline."""
    # Given repeated calls to minimal_config
    # When minimal_config is called twice
    # Then both outputs are byte-identical, use LF, and end in one newline
    raise NotImplementedError


@pytest.mark.skip(reason="Pending implementation stage")
def test_minimal_config_passes_config_check_with_zero_diagnostics() -> None:
    """AC-1: generated config passes `load_config` with zero diagnostics."""
    # Given minimal_config text in a memory repository
    # When load_config checks the generated config
    # Then loaded.config is present and diagnostics are empty
    raise NotImplementedError


@pytest.mark.skip(reason="Pending implementation stage")
def test_init_command_writes_minimal_config_and_prints_confirmation() -> None:
    """AC-1: `InitCommand` writes `.agents/wio/config.toml` and prints confirmation."""
    # Given an initialized repository with no `.agents/wio/config.toml`
    # When InitCommand runs
    # Then it writes minimal_config, prints one confirmation line, and returns 0
    raise NotImplementedError


@pytest.mark.skip(reason="Pending implementation stage")
def test_init_command_refuses_existing_file_dir_or_symlink() -> None:
    """AC-2: `InitCommand` raises `WioError` when `.agents/wio/config.toml` exists."""
    # Given `.agents/wio/config.toml` as file, dir, valid symlink, or broken symlink
    # When InitCommand runs
    # Then it raises WioError naming `.agents/wio/config.toml` without modifying files
    raise NotImplementedError


@pytest.mark.skip(reason="Pending implementation stage")
def test_init_command_refuses_outside_git_repository() -> None:
    """AC-2: `InitCommand` raises `WioError` outside a git repository."""
    # Given a Repository whose root() raises RuntimeError
    # When InitCommand runs
    # Then it raises WioError without writing files or stdout
    raise NotImplementedError
