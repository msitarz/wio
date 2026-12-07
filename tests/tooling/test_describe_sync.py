# SPDX-License-Identifier: Apache-2.0
"""Anti-drift tests keeping `wio.describe` in sync with `wio.cli` parsers."""

import typing
from dataclasses import dataclass
from typing import TYPE_CHECKING

from wio.cli.table import COMMANDS, Component
from wio.describe import describe_command, registered_commands

if TYPE_CHECKING:
    import argparse
    from collections.abc import Sequence

    from wio.describe.models import CommandDescription


@dataclass(frozen=True)
class ParserSurface:
    """Extracted CLI subcommands and option flags of an `ArgumentParser`.

    Attributes:
        flags: Option flags registered on this parser, excluding `-h` and
            `--help`.
        subcommands: Mapping from each subcommand name to its nested surface.
        subcommands_required: Whether choosing a subcommand is mandatory on
            this parser.
    """

    flags: frozenset[str]
    subcommands: dict[str, ParserSurface]
    subcommands_required: bool = False


@dataclass(frozen=True)
class UsageSurface:
    """Parsed subcommand path and option flags of a `CommandForm.usage`.

    Attributes:
        usage: Original usage synopsis string.
        subcommands: Leading subcommand tokens after `wio <command>`.
        flags: Option flag tokens present in the synopsis.
    """

    usage: str
    subcommands: tuple[str, ...]
    flags: frozenset[str]


def extract_parser_surface(parser: argparse.ArgumentParser) -> ParserSurface:
    """Extract flags and nested subcommands from an `ArgumentParser`.

    Args:
        parser: Live argparse parser or subparser to inspect.

    Returns:
        The immutable `ParserSurface` representing registered options and
        subcommands.
    """
    raise NotImplementedError


def extract_usage_surface(usage: str, command: str) -> UsageSurface:
    """Parse subcommand path and option flags from a `CommandForm.usage` string.

    Args:
        usage: Synopsis string beginning with `wio <command>`.
        command: Expected top-level command name.

    Returns:
        The parsed `UsageSurface`.
    """
    raise NotImplementedError


def collect_cli_surfaces() -> dict[str, ParserSurface]:
    """Build live `ParserSurface` objects for every registered CLI command.

    Inspects `wio.cli.dispatch.build_parser(COMMANDS)` and replaces the
    `REMAINDER`-dispatched `trailers` parser with the four `wio.trailers` form
    parsers (`configure_write`, `configure_check`, `configure_fold`,
    `configure_nowork`).

    Returns:
        Mapping from command name to its live `ParserSurface`.
    """
    raise NotImplementedError


def find_command_drift(
    command: str,
    parser_surface: ParserSurface,
    description: CommandDescription,
) -> list[str]:
    """Compare one command's live parser surface against its `CommandDescription`.

    Checks bidirectionally that every documented subcommand and flag exists on
    the live parser and every live subcommand and option flag (excluding `-h` and
    `--help`) is documented in `description.forms`.

    Args:
        command: Command name being verified.
        parser_surface: Live parser surface for `command`.
        description: Descriptor from `wio.describe`.

    Returns:
        Human-readable drift messages naming `command` and each mismatched
        subcommand or flag; empty when synchronized.
    """
    raise NotImplementedError


def test_every_registered_cli_command_has_a_descriptor() -> None:
    """Every command in `wio.cli.table.COMMANDS` has a descriptor in `wio.describe`."""
    # Given the commands wired into the CLI table
    cli_commands = {entry.package for entry in COMMANDS}

    # When the descriptor registry is queried
    described = set(registered_commands())

    # Then the CLI table and descriptor registry match one-to-one
    assert cli_commands == described


def test_descriptor_registry_matches_cli_components() -> None:
    """Every descriptor in `wio.describe` names a `wio.cli.table.Component`."""
    # Given the component names declared in wio.cli.table
    components = set(typing.get_args(Component.__value__))

    # When the descriptor registry is queried
    described = set(registered_commands())

    # Then every described command is a valid component (in-progress components
    # without a wired CLI command yet are allowed)
    assert described <= components


def test_every_registered_descriptor_builds_cleanly() -> None:
    """Calling `describe_command` succeeds for every registered command."""
    # Given every command name in the registry
    names = registered_commands()

    # When each command is described
    descriptions = [describe_command(name) for name in names]

    # Then each description carries its own name, a summary and at least one form
    assert all(
        d.name == n and d.summary and d.forms
        for d, n in zip(descriptions, names, strict=True)
    )


def test_parser_sync_boundary_types_are_defined() -> None:
    """Boundary types and inspection helpers exist for bidirectional parser sync."""
    # Given the typed surface dataclasses and helper signatures
    empty_surface = ParserSurface(flags=frozenset(), subcommands={})
    usage_surface = UsageSurface(usage="wio init", subcommands=(), flags=frozenset())
    helpers: Sequence[object] = (
        extract_parser_surface,
        extract_usage_surface,
        collect_cli_surfaces,
        find_command_drift,
    )

    # When inspected at the architecture boundary
    are_callable = all(callable(fn) for fn in helpers)

    # Then the surfaces are immutable data and every helper is callable
    assert empty_surface.subcommands_required is False
    assert usage_surface.usage == "wio init"
    assert are_callable
