# SPDX-License-Identifier: Apache-2.0
"""The `wio lock` and `wio lock check` CLI command handler."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from wio.errors import WioError
from wio.lock.api import (
    LOCKFILE_PATH,
    build_snapshot,
    diff_snapshots,
    lock_id,
    parse,
    serialize,
)

if TYPE_CHECKING:
    from argparse import Namespace
    from pathlib import Path

    from wio.io.ports import FileSystem, Repository, Stdio
    from wio.lock.ports import SkillLookup
    from wio.models.config import Config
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
            Exit code `0` on success or `1` on drift / missing / malformed
            lockfile.
        """
        config = self.settings.load()
        root = self.repository.root()
        if args.lock_command == "check":
            return self._check(root, config, stdio)
        return self._write(root, config, stdio)

    def _write(self, root: Path, config: Config, stdio: Stdio) -> int:
        """Build, serialize, and write `.agents/wio/wio.lock`."""
        snapshot = build_snapshot(root, config, self.files, self.skills)
        text = serialize(snapshot)
        self.files.write_text(root / LOCKFILE_PATH, text)
        stdio.stdout.write(f"Wrote {LOCKFILE_PATH} ({lock_id(text)}).\n")
        return 0

    def _check(self, root: Path, config: Config, stdio: Stdio) -> int:
        """Compare `.agents/wio/wio.lock` against the working tree."""
        lock_path = root / LOCKFILE_PATH
        if not self.files.exists(lock_path):
            stdio.stderr.write(
                f"Missing lockfile `{LOCKFILE_PATH}`. Run `wio lock` to generate it.\n"
            )
            return 1
        try:
            expected = parse(self.files.read_text(lock_path))
        except WioError as error:
            stdio.stderr.write(f"{error}\n")
            return 1
        actual = build_snapshot(root, config, self.files, self.skills)
        diffs = diff_snapshots(expected, actual)
        if not diffs:
            stdio.stdout.write("Lockfile is up to date.\n")
            return 0
        for entry in diffs:
            stdio.stdout.write(f"{entry.kind}: {entry.section} {entry.key}\n")
        return 1
