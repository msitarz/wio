# SPDX-License-Identifier: Apache-2.0
"""Consolidated workflow validation (`wio check`) component.

Validates project configuration, templates, contracts, rules, and workflow
lockfile in a single invocation with one configuration load.
"""

from typing import TYPE_CHECKING, Final

lazy from wio.check.command import PASSES, CheckCommand, select_topics

if TYPE_CHECKING:
    from argparse import ArgumentParser

    from wio.check.ports import CheckTopic

CHECK_TOPICS: Final[tuple[CheckTopic, ...]] = (
    "config",
    "templates",
    "contracts",
    "rules",
    "lock",
)
"""Canonical order of check topics supported by `wio check`."""


class CheckSpec:
    """What the usage needs to know about `wio check`, and nothing more."""

    name = "check"
    help = "Validate config, templates, contracts, rules, and lockfile."

    def configure(self, parser: ArgumentParser) -> None:
        """Add optional `<topic>` positionals and `--json` to the `check` subparser.

        Args:
            parser: The subparser that `wio.cli` created for `check`.
        """
        parser.add_argument(
            "topics",
            nargs="*",
            choices=CHECK_TOPICS,
            metavar="<topic>",
            help=(
                "Check topics to run (config, templates, contracts, rules, lock); "
                "all by default."
            ),
        )
        parser.add_argument(
            "--json",
            action="store_true",
            help="Write the diagnostics as a JSON array.",
        )


def describe() -> CheckSpec:
    """Describe `wio check` without loading its implementation.

    Returns:
        The command spec of `check`.
    """
    return CheckSpec()


__all__ = [
    "CHECK_TOPICS",
    "PASSES",
    "CheckCommand",
    "CheckSpec",
    "describe",
    "select_topics",
]
