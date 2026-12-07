# SPDX-License-Identifier: Apache-2.0
"""The `wio init` CLI command handler."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from argparse import Namespace

    from wio.io.ports import FileSystem, Repository, Stdio


@dataclass(frozen=True)
class InitCommand:
    """Initialize `.agents/wio/config.toml` in a repository without overwriting.

    Attributes:
        repository: Finds the repository root.
        files: Checks existing paths and writes `.agents/wio/config.toml`.
    """

    repository: Repository
    files: FileSystem

    def run(self, args: Namespace, stdio: Stdio) -> int:
        """Create `.agents/wio/config.toml` if absent and print a confirmation line.

        Args:
            args: Parsed CLI arguments (none accepted beyond `init`).
            stdio: Standard streams for output.

        Returns:
            Exit code `0` after writing `.agents/wio/config.toml`.

        Raises:
            WioError: Outside a git repository or when `.agents/wio/config.toml`
                already exists (file, directory, or symbolic link).
        """
        del args, stdio
        msg = "InitCommand.run is implemented in the implementation stage"
        raise NotImplementedError(msg)
