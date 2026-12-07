# SPDX-License-Identifier: Apache-2.0
"""The `wio init` CLI command handler."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from wio.errors import WioError
from wio.init.template import CONFIG_PATH, minimal_config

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
        del args
        try:
            root = self.repository.root()
        except RuntimeError as error:
            raise WioError(str(error)) from error
        config_path = root / CONFIG_PATH
        if self.files.exists(config_path) or self.files.is_symlink(config_path):
            message = f"{CONFIG_PATH} already exists; refusing to overwrite."
            raise WioError(message)
        self.files.write_text(config_path, minimal_config())
        stdio.stdout.write(f"Initialized {CONFIG_PATH}.\n")
        return 0
