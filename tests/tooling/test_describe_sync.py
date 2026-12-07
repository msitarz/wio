# SPDX-License-Identifier: Apache-2.0
"""Anti-drift tests keeping `wio.describe` in sync with `wio.cli` parsers."""

import argparse
import dataclasses
import typing
from dataclasses import dataclass
from typing import TYPE_CHECKING

from wio.cli.dispatch import build_parser
from wio.cli.table import COMMANDS, Component
from wio.describe import describe_command, registered_commands
from wio.trailers.check import configure_check
from wio.trailers.fold import configure_fold
from wio.trailers.nowork import configure_nowork
from wio.trailers.write import configure_write

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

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
    subcommands: Mapping[str, ParserSurface]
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


_HELP_FLAGS = frozenset({"-h", "--help"})


def extract_parser_surface(parser: argparse.ArgumentParser) -> ParserSurface:
    """Extract flags and nested subcommands from an `ArgumentParser`.

    Args:
        parser: Live argparse parser or subparser to inspect.

    Returns:
        The immutable `ParserSurface` representing registered options and
        subcommands.
    """
    flags: set[str] = set()
    subcommands: dict[str, ParserSurface] = {}
    subcommands_required = False
    for action in parser._actions:  # noqa: SLF001
        if isinstance(action, argparse._SubParsersAction):  # noqa: SLF001
            subcommands_required = subcommands_required or bool(action.required)
            subcommands.update(_subcommand_surfaces(action))
        else:
            flags.update(_option_flags(action))
    return ParserSurface(
        flags=frozenset(flags),
        subcommands=subcommands,
        subcommands_required=subcommands_required,
    )


def _option_flags(action: argparse.Action) -> set[str]:
    """Return the non-help option flags registered on an action."""
    return set(action.option_strings) - _HELP_FLAGS


def _subcommand_surfaces(
    action: argparse._SubParsersAction[argparse.ArgumentParser],
) -> dict[str, ParserSurface]:
    """Return the surfaces for each choice of a subparser action."""
    return {
        name: extract_parser_surface(parser) for name, parser in action.choices.items()
    }


def _is_subcommand_token(token: str) -> bool:
    """Return whether `token` is a bare subcommand word rather than an arg or flag."""
    return bool(token) and token[0].isalpha() and "|" not in token


def _extract_flag(token: str) -> str | None:
    """Extract an option flag name from a usage synopsis token, if any."""
    cleaned = token.lstrip("[").rstrip("].")
    if not cleaned.startswith("-") or len(cleaned) < 2:
        return None
    return cleaned.split("=", maxsplit=1)[0]


def extract_usage_surface(usage: str, command: str) -> UsageSurface:
    """Parse subcommand path and option flags from a `CommandForm.usage` string.

    Args:
        usage: Synopsis string beginning with `wio <command>`.
        command: Expected top-level command name.

    Returns:
        The parsed `UsageSurface`.

    Raises:
        ValueError: If `usage` does not begin with `wio <command>`.
    """
    tokens = usage.split()
    if len(tokens) < 2 or tokens[0] != "wio" or tokens[1] != command:
        msg = f"usage {usage!r} does not start with 'wio {command}'"
        raise ValueError(msg)
    rest = tokens[2:]
    subcommands: list[str] = []
    for token in rest:
        if not _is_subcommand_token(token):
            break
        subcommands.append(token)
    flags = frozenset(
        flag for token in rest[len(subcommands) :] if (flag := _extract_flag(token))
    )
    return UsageSurface(usage=usage, subcommands=tuple(subcommands), flags=flags)


def _form_surface(
    configure: Callable[[argparse.ArgumentParser], None],
) -> ParserSurface:
    """Build and inspect a standalone `ArgumentParser` configured by `configure`."""
    parser = argparse.ArgumentParser()
    configure(parser)
    return extract_parser_surface(parser)


def collect_cli_surfaces() -> dict[str, ParserSurface]:
    """Build live `ParserSurface` objects for every registered CLI command.

    Inspects `wio.cli.dispatch.build_parser(COMMANDS)` and replaces the
    `REMAINDER`-dispatched `trailers` parser with the four `wio.trailers` form
    parsers (`configure_write`, `configure_check`, `configure_fold`,
    `configure_nowork`).

    Returns:
        Mapping from command name to its live `ParserSurface`.
    """
    root_surface = extract_parser_surface(build_parser(COMMANDS))
    surfaces = dict(root_surface.subcommands)
    write_surface = _form_surface(configure_write)
    surfaces["trailers"] = ParserSurface(
        flags=write_surface.flags,
        subcommands={
            "check": _form_surface(configure_check),
            "fold": _form_surface(configure_fold),
            "none": _form_surface(configure_nowork),
        },
        subcommands_required=False,
    )
    return surfaces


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
    problems: list[str] = []
    seen: set[tuple[str, ...]] = set()
    for form in description.forms:
        usage = extract_usage_surface(form.usage, command)
        problems.extend(_form_drift(command, parser_surface, usage, seen))
    problems.extend(_missing_subcommands(command, parser_surface, seen))
    return problems


def _form_drift(
    command: str,
    surface: ParserSurface,
    usage: UsageSurface,
    seen: set[tuple[str, ...]],
) -> list[str]:
    """Report mismatches for one form and mark its known subcommand paths."""
    path: tuple[str, ...] = ()
    for part in usage.subcommands:
        if part not in surface.subcommands:
            return [f"{command}: unknown subcommand {' '.join((*path, part))}"]
        path = (*path, part)
        seen.add(path)
        surface = surface.subcommands[part]
    label = " ".join((command, *path))
    problems: list[str] = []
    if surface.subcommands_required:
        problems.append(f"{label}: required subcommand missing in {usage.usage}")
    problems.extend(
        f"{label}: unknown flag {flag}" for flag in sorted(usage.flags - surface.flags)
    )
    problems.extend(
        f"{label}: undocumented flag {flag}"
        for flag in sorted(surface.flags - usage.flags)
    )
    return problems


def _missing_subcommands(
    command: str,
    surface: ParserSurface,
    seen: set[tuple[str, ...]],
    path: tuple[str, ...] = (),
) -> list[str]:
    """Report parser subcommands absent from the described form paths."""
    problems: list[str] = []
    for name, child in surface.subcommands.items():
        child_path = (*path, name)
        if child_path not in seen:
            problems.append(
                f"{command}: undocumented subcommand {' '.join(child_path)}"
            )
        problems.extend(_missing_subcommands(command, child, seen, child_path))
    return problems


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


def test_parser_inspection_covers_all_commands_and_trailers_forms() -> None:
    """Wired parser inspection covers all 11 commands and all `trailers` forms."""
    # Given the registered command names and descriptors
    names = set(registered_commands())

    # When live CLI surfaces and usage surfaces are collected
    surfaces = collect_cli_surfaces()
    parsed_usages: Sequence[UsageSurface] = [
        extract_usage_surface(form.usage, name)
        for name in names
        for form in describe_command(name).forms
    ]

    # Then all 11 commands, nested trailers forms, and usage synopses resolve
    assert set(surfaces) == names
    trailers = surfaces["trailers"]
    assert set(trailers.subcommands) == {"check", "fold", "none"}
    assert trailers.subcommands["fold"].subcommands_required is True
    assert set(trailers.subcommands["fold"].subcommands) == {"block", "body"}
    assert len(parsed_usages) >= len(names)
    assert callable(find_command_drift)


def test_described_forms_match_live_parsers() -> None:
    """Every documented form and parser subcommand has matching flags."""
    # Given the live parser surfaces and registered descriptions
    surfaces = collect_cli_surfaces()

    # When each form is compared against its command's parser
    problems = [
        problem
        for name, surface in surfaces.items()
        for problem in find_command_drift(name, surface, describe_command(name))
    ]

    # Then neither side has undocumented or nonexistent options and subcommands
    assert not problems, "\n".join(problems)


def test_parser_sync_reports_drift_in_both_directions() -> None:
    """Parser sync detects missing and nonexistent flags and subcommands."""
    # Given a parser with a required subcommand and one option
    leaf = ParserSurface(flags=frozenset({"--real"}), subcommands={})
    surface = ParserSurface(
        flags=frozenset(), subcommands={"real": leaf}, subcommands_required=True
    )
    original = describe_command("init")
    form = original.forms[0]
    description = dataclasses.replace(
        original,
        forms=(
            dataclasses.replace(form, usage="wio init real --fake"),
            dataclasses.replace(form, usage="wio init ghost"),
            dataclasses.replace(form, usage="wio init"),
        ),
    )

    # When its altered forms are compared to the parser
    problems = find_command_drift("init", surface, description)
    missing = find_command_drift(
        "init",
        surface,
        dataclasses.replace(
            original, forms=(dataclasses.replace(form, usage="wio init"),)
        ),
    )

    # Then both flag directions, unknown and missing subcommands are reported
    assert any("unknown flag --fake" in problem for problem in problems)
    assert any("undocumented flag --real" in problem for problem in problems)
    assert any("unknown subcommand ghost" in problem for problem in problems)
    assert any("required subcommand missing" in problem for problem in problems)
    assert any("undocumented subcommand real" in problem for problem in missing)
