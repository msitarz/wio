# SPDX-License-Identifier: Apache-2.0
"""The `wio lock` and `wio lock check` CLI command handler."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from argparse import Namespace

    from wio.io.ports import FileSystem, Repository, Stdio
    from wio.lock.ports import SkillLookup
    from wio.ports import Settings


@dataclass(frozen=True)
class LockCommand:
    """Run `wio lock` or `wio lock check` over the repository's workflow inputs.

    Attributes:
        repository: Finds the repository root.
        files: Reads workflow inputs and writes `.agents/wio/wio.lock`.
        settings: Loads and validates `.agents/wio/config.toml`.
        skills: Resolves project skills referenced by stages.
    """

    repository: Repository
    files: FileSystem
    settings: Settings
    skills: SkillLookup

    def run(self, args: Namespace, stdio: Stdio) -> int:
        """Dispatch `wio lock` or `wio lock check`.

        Args:
            args: Parsed arguments carrying `lock_command` (`None` or `"check"`).
            stdio: Standard streams for output.

        Returns:
            Exit code `0` on success or non-zero on drift/error.
        """
        raise NotImplementedError
