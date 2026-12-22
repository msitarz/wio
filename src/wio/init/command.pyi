# SPDX-License-Identifier: Apache-2.0
"""Typed boundary for the `wio init` CLI command handler."""

from argparse import Namespace
from dataclasses import dataclass

from wio.env.ports import Environment
from wio.io.ports import FileSystem, Repository, Stdio

@dataclass(frozen=True)
class InitCommand:
    """Initialize `.agents/wio/config.toml` and starter skills without overwriting.

    Attributes:
        repository: Finds the repository root.
        files: Checks existing paths, writes files, and creates relative
            symbolic links.
        environment: Reads environment variables for active harness detection.
    """

    repository: Repository
    files: FileSystem
    environment: Environment

    def run(self, args: Namespace, stdio: Stdio) -> int:
        """Scaffold starter config, skills, and optional Claude skill symlinks.

        Guarantees:
            - Refuses non-repository directories by turning `Repository.root()`'s
              `RuntimeError` into `WioError` without writing anything.
            - Refuses any pre-existing file, directory, valid symlink, or broken
              symlink at any planned target or non-directory parent path before
              writing any file or symlink, raising `WioError` naming the
              conflicting path and writing nothing to `stdio.stdout`.
            - Writes `.agents/wio/config.toml` always; when skills are enabled
              (default), writes all four `starter_skills()` in sorted order and
              reports each created path on `stdio.stdout`.
            - When `args.no_skills` is `True`, suppresses both starter skill
              creation and Claude symlinks, writing only
              `.agents/wio/config.toml` and printing a single line.
            - When skills are enabled and either `args.skills_symlink_claude` is
              `True` or `resolve_active_harness(DEFAULT_HARNESSES, (),
              self.environment.get) == "claude-code"`, creates relative symlinks
              `.claude/skills/<name> -> ../../.agents/skills/<name>` in sorted
              skill order, preserves unrelated entries under `.claude/skills/`,
              and prints each `Symlinked ...` line on `stdio.stdout`.
            - When symlinking is disabled, `.claude/` conflicts do not block
              initialization.

        Args:
            args: Parsed CLI namespace carrying `no_skills` (`bool`) and
                `skills_symlink_claude` (`bool`).
            stdio: Standard streams for output.

        Returns:
            Exit code `0` after all planned writes and symlinks succeed.

        Raises:
            WioError: Outside a git repository or when any planned target or
                parent path conflicts with an existing entry.
        """
        ...
