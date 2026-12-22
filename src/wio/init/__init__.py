# SPDX-License-Identifier: Apache-2.0
"""Project initialization (`wio init`) component.

Generates a deterministic starter `.agents/wio/config.toml` declaring a default
`deliver` pipeline (`implement`, `review`) alongside the four repo-agnostic
starter skills under `.agents/skills/`, with optional relative symlinks under
`.claude/skills/` when requested or running under `claude-code`.
"""

from typing import TYPE_CHECKING

lazy from wio.init.command import InitCommand
lazy from wio.init.skills import (
    CLAUDE_SKILLS_DIR,
    STARTER_SKILL_NAMES,
    STARTER_SKILLS_DIR,
    StarterSkill,
    starter_skills,
)
lazy from wio.init.template import CONFIG_PATH, minimal_config

if TYPE_CHECKING:
    from argparse import ArgumentParser


class InitSpec:
    """What the usage needs to know about `wio init`, and nothing more."""

    name = "init"
    help = "Initialize .agents/wio/config.toml and starter skills in the repository."

    def configure(self, parser: ArgumentParser) -> None:
        """Configure the `init` subparser with starter-skill and symlink flags.

        Args:
            parser: The subparser that `wio.cli` created for `init`.
        """
        group = parser.add_mutually_exclusive_group()
        group.add_argument(
            "--no-skills",
            action="store_true",
            help="Write only .agents/wio/config.toml without starter skills.",
        )
        group.add_argument(
            "--skills-symlink-claude",
            action="store_true",
            help="Create .claude/skills symlinks pointing to .agents/skills.",
        )


def describe() -> InitSpec:
    """Describe `wio init` without loading its implementation.

    Returns:
        The command spec of `init`.
    """
    return InitSpec()


__all__ = [
    "CLAUDE_SKILLS_DIR",
    "CONFIG_PATH",
    "STARTER_SKILLS_DIR",
    "STARTER_SKILL_NAMES",
    "InitCommand",
    "InitSpec",
    "StarterSkill",
    "describe",
    "minimal_config",
    "starter_skills",
]
