# SPDX-License-Identifier: Apache-2.0
"""The `wio lock` and `wio lock check` CLI command handler."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from wio.lock.api import (
    LOCKFILE_PATH,
    build_snapshot,
    check_lockfile_diagnostics,
    lock_id,
    serialize,
)
from wio.models.diagnostics import has_error
lazy from wio.formats import render_check

if TYPE_CHECKING:
    from argparse import Namespace
    from pathlib import Path

    from wio.io.ports import FileSystem, Repository, Stdio
    from wio.lock.ports import SkillLookup
    from wio.models.config import Config
    from wio.ports import Settings

PASSES: Final = "The lockfile passes."
"""Banner written to `stdout` in text mode when no diagnostics are emitted."""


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
            args: Parsed arguments carrying `lock_command` (`None` or `"check"`),
                and `json` when `lock_command` is `"check"`.
            stdio: Standard streams for output.

        Returns:
            Exit code `0` on success or `1` on drift / missing / unreadable /
            malformed lockfile.
        """
        config = self.settings.load()
        root = self.repository.root()
        if args.lock_command == "check":
            return self._check(root, config, stdio, as_json=args.json)
        return self._write(root, config, stdio)

    def _write(self, root: Path, config: Config, stdio: Stdio) -> int:
        """Build, serialize, and write `.agents/wio/wio.lock`."""
        snapshot = build_snapshot(root, config, self.files, self.skills)
        text = serialize(snapshot)
        self.files.write_text(root / LOCKFILE_PATH, text)
        stdio.stdout.write(f"Wrote {LOCKFILE_PATH} ({lock_id(text)}).\n")
        return 0

    def _check(self, root: Path, config: Config, stdio: Stdio, *, as_json: bool) -> int:
        """Render `check_lockfile_diagnostics` for `.agents/wio/wio.lock`."""
        diagnostics = check_lockfile_diagnostics(
            root, config, self.files, self.skills, missing_is_error=True
        )
        stdio.stdout.write(render_check(diagnostics, as_json=as_json, passes=PASSES))
        return int(has_error(diagnostics))
