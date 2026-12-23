# SPDX-License-Identifier: Apache-2.0
"""Workflow lockfile (`wio lock`) component.

Snapshots workflow inputs (`config`, `templates`, `rules`, and project
`skills`), serializes and parses `.agents/wio/wio.lock`, computes `lock_id`,
and diffs committed lockfiles against the working tree.
"""

from typing import TYPE_CHECKING

lazy from wio.lock.api import (
    LOCKFILE_PATH,
    ConfigEntry,
    DiffEntry,
    DiffKind,
    LockSection,
    LockSnapshot,
    RuleEntry,
    SkillEntry,
    TemplateEntry,
    build_snapshot,
    diff_snapshots,
    lock_id,
    parse,
    serialize,
)
lazy from wio.lock.command import LockCommand

if TYPE_CHECKING:
    from argparse import ArgumentParser


class LockSpec:
    """What the usage needs to know about `wio lock`, and nothing more."""

    name = "lock"
    help = "Write or check the workflow lockfile (.agents/wio/wio.lock)."

    def configure(self, parser: ArgumentParser) -> None:
        """Add optional `check` subcommand to the `lock` subparser.

        Args:
            parser: The subparser that `wio.cli` created for `lock`.
        """
        subparsers = parser.add_subparsers(dest="lock_command", metavar="<subcommand>")
        checked = subparsers.add_parser(
            "check",
            help="Check `.agents/wio/wio.lock` against the working tree.",
        )
        checked.add_argument(
            "--json",
            action="store_true",
            help=(
                "Write the diagnostics as a JSON array of severity, where and message."
            ),
        )


def describe() -> LockSpec:
    """Describe `wio lock` without loading its implementation.

    Returns:
        The command spec of `lock`.
    """
    return LockSpec()


__all__ = [
    "LOCKFILE_PATH",
    "ConfigEntry",
    "DiffEntry",
    "DiffKind",
    "LockCommand",
    "LockSection",
    "LockSnapshot",
    "LockSpec",
    "RuleEntry",
    "SkillEntry",
    "TemplateEntry",
    "build_snapshot",
    "describe",
    "diff_snapshots",
    "lock_id",
    "parse",
    "serialize",
]
