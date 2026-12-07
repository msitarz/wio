# SPDX-License-Identifier: Apache-2.0
"""Minimal project initialization (`wio init`) component.

Generates a deterministic starter `.agents/wio/config.toml` declaring a default
`deliver` pipeline (`implement`, `review`) so template-less Works can be
created and advanced immediately.
"""

from typing import TYPE_CHECKING

lazy from wio.init.command import InitCommand
lazy from wio.init.template import CONFIG_PATH, minimal_config

if TYPE_CHECKING:
    from argparse import ArgumentParser


class InitSpec:
    """What the usage needs to know about `wio init`, and nothing more."""

    name = "init"
    help = "Initialize a minimal .agents/wio/config.toml in the repository."

    def configure(self, parser: ArgumentParser) -> None:
        """Configure the `init` subparser with no flags or subcommands.

        Args:
            parser: The subparser that `wio.cli` created for `init`.
        """
        parser.set_defaults()


def describe() -> InitSpec:
    """Describe `wio init` without loading its implementation.

    Returns:
        The command spec of `init`.
    """
    return InitSpec()


__all__ = [
    "CONFIG_PATH",
    "InitCommand",
    "InitSpec",
    "describe",
    "minimal_config",
]
