# SPDX-License-Identifier: Apache-2.0
"""Anti-drift tests keeping `wio.describe` in sync with `wio.cli` parsers."""

import argparse
import dataclasses
import re
import typing
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pytest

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


type Positionals = tuple[tuple[str, int | str], ...]
"""Ordered positional names and their argparse argument counts."""


@dataclass(frozen=True)
class OptionShape:
    """The number of values, presence requirement, and repeatability of a flag."""

    nargs: int | str
    required: bool
    repeatable: bool


@dataclass(frozen=True)
class ParserSurface:
    """Invocation structure declared by an `ArgumentParser`.

    Attributes:
        options: Option flags and their shapes, excluding help.
        subcommands: Mapping from each subcommand name to its nested surface.
        subcommands_required: Whether a subcommand is needed to do more than
            print help.
        positionals: Positional arguments of this form in parser order.
        exclusive_groups: Mutually exclusive option flags and their requirements.
    """

    options: Mapping[str, OptionShape]
    subcommands: Mapping[str, ParserSurface]
    subcommands_required: bool = False
    positionals: Positionals = ()
    exclusive_groups: Mapping[frozenset[str], bool] = field(default_factory=dict)


@dataclass(frozen=True)
class UsageSurface:
    """Invocation structure of a `CommandForm.usage`.

    Attributes:
        usage: Original usage synopsis string.
        subcommands: Leading subcommand tokens after `wio <command>`.
        options: Option flags and their shapes as written in the synopsis.
        positionals: Positional arguments of this form in synopsis order.
        exclusive_groups: Mutually exclusive option flags and their requirements.
    """

    usage: str
    subcommands: tuple[str, ...]
    options: Mapping[str, OptionShape]
    positionals: Positionals
    exclusive_groups: Mapping[frozenset[str], bool]


_HELP_FLAGS = frozenset({"-h", "--help"})
_OPTION = re.compile(r"(?<![^\s\[(])(--?[\w-]+)(?: (\[<[^>]+>\]|<[^>]+>))?(\]?\.\.\.)?")
_POSITIONAL = re.compile(r"(?P<bracket>\[)?<([^>]+)>( \.\.\.)?(?(bracket)\])")
_EXCLUSIVE_GROUP = re.compile(
    r"([\[(])((?:[^\[\]()]|\[<[^>]+>\])*\|(?:[^\[\]()]|\[<[^>]+>\])*)[\])]"
)
_POSITIONAL_LABELS: dict[tuple[str, tuple[str, ...], str], str] = {
    ("contracts", ("show",), "id-or-path"): "work",
    ("rules", ("show",), "rule-id"): "reference",
    ("rules", ("list",), "reference"): "references",
}


def extract_parser_surface(parser: argparse.ArgumentParser) -> ParserSurface:
    """Extract the invocation structure declared by an `ArgumentParser`.

    Args:
        parser: Live argparse parser or subparser to inspect.

    Returns:
        The registered forms, their arguments, and their argument constraints.
    """
    subcommands: dict[str, ParserSurface] = {}
    subcommands_required = False
    actions = parser._actions  # noqa: SLF001
    for action in actions:
        if isinstance(action, argparse._SubParsersAction):  # noqa: SLF001
            subcommands_required = subcommands_required or action.required
            subcommands.update(_subcommand_surfaces(action))
    # A group's default help is implicit, just like its help flags.
    if subcommands and parser.format_help in parser._defaults.values():  # noqa: SLF001
        subcommands_required = True
    return ParserSurface(
        options={
            flag: _parser_option(action)
            for action in actions
            for flag in _option_flags(action)
        },
        subcommands=subcommands,
        subcommands_required=subcommands_required,
        positionals=_parser_positionals(actions),
        exclusive_groups=_parser_exclusive_groups(parser),
    )


def _option_flags(action: argparse.Action) -> set[str]:
    """Return the non-help option flags registered on an action."""
    return set(action.option_strings) - _HELP_FLAGS


def _argument_count(action: argparse.Action) -> int | str:
    """Use argparse's count, with the default count written as one."""
    return 1 if action.nargs is None else action.nargs


def _parser_positionals(actions: Sequence[argparse.Action]) -> Positionals:
    """Return parser positionals in order, preserving public metavar names."""
    positionals = []
    for action in actions:
        if action.option_strings or isinstance(action, argparse._SubParsersAction):  # noqa: SLF001
            continue
        name = action.metavar if isinstance(action.metavar, str) else action.dest
        positionals.append((name.strip("<>").lower(), _argument_count(action)))
    return tuple(positionals)


def _parser_option(action: argparse.Action) -> OptionShape:
    """Return the argument shape of an option declared in the parser."""
    return OptionShape(
        _argument_count(action),
        action.required,
        isinstance(action, (argparse._AppendAction, argparse._CountAction)),  # noqa: SLF001
    )


def _parser_exclusive_groups(
    parser: argparse.ArgumentParser,
) -> dict[frozenset[str], bool]:
    """Return the parser's exclusive groups and their requirements."""
    groups = {}
    for group in parser._mutually_exclusive_groups:  # noqa: SLF001
        actions = group._group_actions  # noqa: SLF001
        flags = frozenset(flag for action in actions for flag in _option_flags(action))
        groups[flags] = group.required
    return groups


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


def _usage_options(arguments: str) -> dict[str, OptionShape]:
    """Read the option value, optional brackets, and repetition marker."""
    options: dict[str, OptionShape] = {}
    for item in _OPTION.finditer(arguments):
        flag, value, repeated = item.groups()
        prefix = arguments[: item.start()]
        required = prefix.count("[") == prefix.count("]") and prefix.count(
            "("
        ) == prefix.count(")")
        nargs = 0 if value is None else "?" if value.startswith("[") else 1
        options[flag] = OptionShape(nargs, required, bool(repeated))
    return options


def _usage_positionals(
    arguments: str, command: str, subcommands: tuple[str, ...]
) -> Positionals:
    """Read positional names and counts from a synopsis with its flags removed."""
    return tuple(
        (
            _POSITIONAL_LABELS.get((command, subcommands, name), name),
            _positional_count(bool(bracket), bool(repeated)),
        )
        for bracket, name, repeated in _POSITIONAL.findall(arguments)
    )


def _positional_count(optional: bool, repeated: bool) -> int | str:  # noqa: FBT001
    """Convert the synopsis markers to the corresponding argparse count."""
    match optional, repeated:
        case True, True:
            return "*"
        case False, True:
            return "+"
        case True, False:
            return "?"
        case False, False:
            return 1


def _usage_exclusive_groups(arguments: str) -> dict[frozenset[str], bool]:
    """Read alternatives separated by pipes in square brackets or parentheses."""
    return {
        frozenset(item[1] for item in _OPTION.finditer(group)): opening == "("
        for opening, group in _EXCLUSIVE_GROUP.findall(arguments)
    }


def extract_usage_surface(usage: str, command: str) -> UsageSurface:
    """Parse the invocation structure from a `CommandForm.usage` string.

    Args:
        usage: Synopsis string beginning with `wio <command>`.
        command: Expected top-level command name.

    Returns:
        The parsed `UsageSurface`.

    Raises:
        ValueError: If the synopsis starts with another command or has unparsed text.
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
    path = tuple(subcommands)
    arguments = " ".join(rest[len(path) :])
    positionals = _OPTION.sub("", arguments)
    if unparsed := _POSITIONAL.sub("", positionals).strip(" []()|"):
        msg = f"{usage!r} contains unexpected syntax: {unparsed!r}"
        raise ValueError(msg)
    return UsageSurface(
        usage=usage,
        subcommands=path,
        options=_usage_options(arguments),
        positionals=_usage_positionals(positionals, command, path),
        exclusive_groups=_usage_exclusive_groups(arguments),
    )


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
    surfaces["trailers"] = dataclasses.replace(
        write_surface,
        subcommands={
            "check": _form_surface(configure_check),
            "fold": _form_surface(configure_fold),
            "none": _form_surface(configure_nowork),
        },
    )
    return surfaces


def find_command_drift(
    command: str,
    parser_surface: ParserSurface,
    description: CommandDescription,
) -> list[str]:
    """Compare one command's live parser surface against its `CommandDescription`.

    Checks that described subcommands, positional arguments and option flags
    agree with the live parser in both directions. Help flags are implicit.

    Args:
        command: Command name being verified.
        parser_surface: Live parser surface for `command`.
        description: Descriptor from `wio.describe`.

    Returns:
        Human-readable drift messages naming `command` and each mismatched
        subcommand or flag; empty when synchronized.
    """
    problems: list[str] = []
    seen: dict[tuple[str, ...], set[Positionals]] = {}
    for form in description.forms:
        try:
            usage = extract_usage_surface(form.usage, command)
        except ValueError as error:
            problems.append(f"{command}: {error}")
            continue
        problems.extend(_form_drift(command, parser_surface, usage, seen))
    problems.extend(_form_coverage(command, parser_surface, seen))
    return problems


def _form_drift(
    command: str,
    surface: ParserSurface,
    usage: UsageSurface,
    seen: dict[tuple[str, ...], set[Positionals]],
) -> list[str]:
    """Report mismatches for one form and mark its known subcommand paths."""
    path: tuple[str, ...] = ()
    for part in usage.subcommands:
        if part not in surface.subcommands:
            return [f"{command}: unknown subcommand {' '.join((*path, part))}"]
        path = (*path, part)
        seen.setdefault(path, set())
        surface = surface.subcommands[part]
    seen.setdefault(path, set()).update(_positional_variants(usage.positionals))
    label = " ".join((command, *path))
    problems: list[str] = []
    if surface.subcommands_required:
        problems.append(f"{label}: required subcommand missing in {usage.usage}")
    problems.extend(
        f"{label}: unknown flag {flag}"
        for flag in sorted(usage.options.keys() - surface.options.keys())
    )
    problems.extend(
        f"{label}: undocumented flag {flag}"
        for flag in sorted(surface.options.keys() - usage.options.keys())
    )
    problems.extend(_option_drift(label, surface, usage))
    return problems


def _option_drift(label: str, surface: ParserSurface, usage: UsageSurface) -> list[str]:
    """Compare values, presence, repetition, and exclusive groups of known flags."""
    mismatches = []
    for flag in sorted(usage.options.keys() & surface.options.keys()):
        expected = surface.options[flag]
        if label == "contracts skeleton" and flag == "--work":
            # The handler requires --work even though argparse accepts its absence.
            expected = dataclasses.replace(expected, required=True)
        actual = usage.options[flag]
        if actual != expected:
            mismatches.append(f"{label}: flag shape for {flag}: {actual} != {expected}")
    if usage.exclusive_groups != surface.exclusive_groups:
        mismatches.append(f"{label}: mutually exclusive groups differ from the parser")
    return mismatches


def _positional_variants(positionals: Positionals) -> set[Positionals]:
    """Expand optional single positionals so equivalent split forms compare equally."""
    variants: set[Positionals] = {()}
    for name, count in positionals:
        present_count = 1 if count == "?" else count
        included: set[Positionals] = {
            variant + ((name, present_count),) for variant in variants
        }
        if count == "?":
            included.update(variants)
        variants = included
    return variants


def _form_coverage(
    command: str,
    surface: ParserSurface,
    seen: Mapping[tuple[str, ...], set[Positionals]],
    path: tuple[str, ...] = (),
) -> list[str]:
    """Report missing subcommands or missing and extra positional variants."""
    problems = _default_form_drift(" ".join((command, *path)), surface, seen.get(path))
    for name, child in surface.subcommands.items():
        child_path = (*path, name)
        if child_path not in seen:
            problems.append(
                f"{command}: undocumented subcommand {' '.join(child_path)}"
            )
        else:
            problems.extend(_form_coverage(command, child, seen, child_path))
    return problems


def _default_form_drift(
    label: str, surface: ParserSurface, actual: set[Positionals] | None
) -> list[str]:
    """Compare the forms without a following subcommand at this parser level."""
    if not actual:
        return (
            []
            if surface.subcommands_required
            else [f"{label}: undocumented invocation form"]
        )
    if actual != _positional_variants(surface.positionals):
        return [f"{label}: positional arguments differ from the parser"]
    return []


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
    """Every documented form matches the corresponding live invocation."""
    # Given the live parser surfaces and registered descriptions
    surfaces = collect_cli_surfaces()

    # When each form is compared against its command's parser
    problems = [
        problem
        for name, surface in surfaces.items()
        for problem in find_command_drift(name, surface, describe_command(name))
    ]

    # Then subcommands and their argument forms agree in both directions
    assert not problems, "\n".join(problems)


def test_parser_sync_reports_drift_in_both_directions() -> None:
    """Parser sync detects missing and nonexistent flags and subcommands."""
    # Given a parser with a required subcommand and one option
    leaf = ParserSurface(
        options={"--real": OptionShape(0, required=False, repeatable=False)},
        subcommands={},
    )
    surface = ParserSurface(
        options={}, subcommands={"real": leaf}, subcommands_required=True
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


@pytest.mark.parametrize(
    ("command", "original", "changed", "diagnostic"),
    [
        (
            "context",
            "<work> <action> <stage>",
            "<action> <work>",
            "positional arguments",
        ),
        (
            "context",
            "[--output [<path>] | --inline]",
            "[--output <path> | --inline]",
            "flag shape for --output",
        ),
        (
            "trailers",
            "[--cite <KEY=RESULT>]...",
            "[--cite <KEY=RESULT>]",
            "flag shape for --cite",
        ),
        ("log", "--result <r>", "[--result <r>]", "flag shape for --result"),
        ("rules", " | ", "] [", "mutually exclusive groups"),
        ("describe", " | ", "] [", "mutually exclusive groups"),
    ],
)
def test_parser_sync_reports_argument_shape_drift(
    command: str, original: str, changed: str, diagnostic: str
) -> None:
    """Parser sync detects changed positionals, option values, and option grouping."""
    # Given an invocation whose syntax changed while its option names stayed the same
    baseline = describe_command(command)
    description = dataclasses.replace(
        baseline,
        forms=tuple(
            dataclasses.replace(form, usage=form.usage.replace(original, changed))
            for form in baseline.forms
        ),
    )

    # When the changed description is compared to the same live parser
    problems = find_command_drift(command, collect_cli_surfaces()[command], description)

    # Then the mismatch is reported for the relevant invocation
    assert any(
        problem.startswith(command) and diagnostic in problem for problem in problems
    )


@pytest.mark.parametrize("command", ["lock", "trailers"])
def test_parser_sync_reports_omitted_default_form(command: str) -> None:
    """A command's default form must be documented along with its subcommands."""
    # Given the installed command with its default invocation omitted from the synopsis
    baseline = describe_command(command)
    description = dataclasses.replace(baseline, forms=baseline.forms[1:])

    # When the remaining forms are compared to the same live parser
    problems = find_command_drift(command, collect_cli_surfaces()[command], description)

    # Then the missing default invocation is reported
    assert f"{command}: undocumented invocation form" in problems


def test_parser_sync_reports_stray_syntax() -> None:
    """A synopsis with stray text cannot match the parser's arguments."""
    # Given the next synopsis with an unexpected trailing word
    baseline = describe_command("next")
    (form,) = baseline.forms
    changed = dataclasses.replace(form, usage=f"{form.usage} extra")
    description = dataclasses.replace(baseline, forms=(changed,))

    # When the changed form is compared to the same live parser
    problems = find_command_drift("next", collect_cli_surfaces()["next"], description)

    # Then the error names the stray word and its command
    assert any(
        "next:" in problem and "unexpected syntax: 'extra'" in problem
        for problem in problems
    )
