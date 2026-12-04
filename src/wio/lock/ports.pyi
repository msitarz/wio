# SPDX-License-Identifier: Apache-2.0
"""Ports consumed by `wio.lock`."""

from typing import Protocol

from wio.models.skill import FoundSkill

class SkillLookup(Protocol):
    """Read-only port resolving project skills inside the repository."""

    def find_skill(self, name: str) -> FoundSkill | None:
        """Find a project skill by name and return its directory and content hash.

        Args:
            name: Declared skill name from a stage configuration.

        Returns:
            `FoundSkill` when present in the repository's skill directories,
            or `None` when absent (including user-level skills).
        """
        ...
