# SPDX-License-Identifier: Apache-2.0
"""Next step advisor (`wio next`) component.

Reads effective `Wio-*` records from git history, evaluates Work state and
staleness, and advises the next action and stage for each Work.
"""

from typing import TYPE_CHECKING

lazy from wio.next.command import NextCommand, WorkSource
lazy from wio.next.history import EffectiveRecord, read_effective_records
lazy from wio.next.render import render_step, render_steps
lazy from wio.next.state import NextStep, WorkStatus, WorkSummary, evaluate_next

if TYPE_CHECKING:
    from argparse import ArgumentParser


class NextSpec:
    """What the usage needs to know about `wio next`, and nothing more."""

    name = "next"
    help = "Advise the next action and stage for active Works."

    def configure(self, parser: ArgumentParser) -> None:
        """Add `--json` and optional `<work>` to the `next` subparser.

        Args:
            parser: The subparser that `wio.cli` created for `next`.
        """
        parser.add_argument(
            "--json",
            action="store_true",
            default=False,
            help="Write the advice as single-line JSON.",
        )
        parser.add_argument(
            "work",
            nargs="?",
            metavar="<work>",
            help="Work id to inspect; omit to list all ready Works.",
        )


def describe() -> NextSpec:
    """Describe `wio next` without loading its implementation.

    Returns:
        The command spec of `next`.
    """
    return NextSpec()


__all__ = [
    "EffectiveRecord",
    "NextCommand",
    "NextSpec",
    "NextStep",
    "WorkSource",
    "WorkStatus",
    "WorkSummary",
    "describe",
    "evaluate_next",
    "read_effective_records",
    "render_step",
    "render_steps",
]
