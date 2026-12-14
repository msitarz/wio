# SPDX-License-Identifier: Apache-2.0
"""Self-description models, registry, renderers and CLI spec for `wio describe`."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from argparse import ArgumentParser

lazy from wio.describe.command import DescribeCommand
lazy from wio.describe.delivery import DescribeServices
lazy from wio.describe.models import (
    CommandDescription,
    CommandForm,
    CommandSummary,
    Concept,
    EngineDescription,
    ExitCode,
    ReferenceEntry,
    ReferenceTable,
    WorkflowStep,
)
lazy from wio.describe.registry import (
    describe_command,
    describe_engine,
    registered_commands,
)
lazy from wio.describe.render import (
    render_command_json,
    render_command_text,
    render_engine_json,
    render_engine_text,
)


class DescribeSpec:
    """What the usage needs to know about `wio describe`, and nothing more."""

    name = "describe"
    help = "Describe the wio engine or one subcommand offline."

    def configure(self, parser: ArgumentParser) -> None:
        """Add `[<command>]`, `--example`, `--json`, `--output`, and `--inline`.

        Args:
            parser: The subparser that `wio.cli` created for `describe`.
        """
        parser.add_argument(
            "describe_command",
            nargs="?",
            default=None,
            metavar="<command>",
            help="Subcommand to describe; omit for the engine overview.",
        )
        parser.add_argument(
            "--example",
            action="store_true",
            help="Include complete, valid examples for the engine or subcommand.",
        )
        parser.add_argument(
            "--json",
            action="store_true",
            help="Write the description as a single-line JSON object.",
        )
        delivery = parser.add_mutually_exclusive_group()
        delivery.add_argument(
            "--output",
            nargs="?",
            const=None,
            default=False,
            type=_output_path,
            metavar="<path>",
            help="Write the description to a file and print its path.",
        )
        delivery.add_argument(
            "--inline",
            action="store_true",
            help="Write the description inline to stdout even in a harness.",
        )


def _output_path(value: str) -> str:
    """Accept only a non-empty path string for `--output`."""
    if value:
        return value
    from argparse import ArgumentTypeError

    message = "output path cannot be empty"
    raise ArgumentTypeError(message)


def describe() -> DescribeSpec:
    """Describe `wio describe` without loading its implementation.

    Returns:
        The command spec of `describe`.
    """
    return DescribeSpec()


__all__ = [
    "CommandDescription",
    "CommandForm",
    "CommandSummary",
    "Concept",
    "DescribeCommand",
    "DescribeServices",
    "DescribeSpec",
    "EngineDescription",
    "ExitCode",
    "ReferenceEntry",
    "ReferenceTable",
    "WorkflowStep",
    "describe",
    "describe_command",
    "describe_engine",
    "registered_commands",
    "render_command_json",
    "render_command_text",
    "render_engine_json",
    "render_engine_text",
]
