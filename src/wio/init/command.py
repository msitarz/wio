# SPDX-License-Identifier: Apache-2.0
"""The `wio init` CLI command handler."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from wio.errors import WioError
from wio.formats.delivery import resolve_active_harness
from wio.init.skills import CLAUDE_SKILLS_DIR, STARTER_SKILLS_DIR, starter_skills
from wio.init.template import CONFIG_PATH, minimal_config
from wio.models.config import Log

if TYPE_CHECKING:
    from argparse import Namespace

    from wio.env.ports import Environment
    from wio.init.skills import StarterSkill
    from wio.io.ports import FileSystem, Repository, Stdio


def _symlink_target(name: str) -> Path:
    """Return the relative target for `.claude/skills/<name>`."""
    return Path("../..") / STARTER_SKILLS_DIR / name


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

        Args:
            args: Parsed CLI namespace carrying `no_skills` (`bool`) and
                `skills_symlink_claude` (`bool`).
            stdio: Standard streams for output.

        Returns:
            Exit code `0` after all planned writes and symlinks succeed.

        Raises:
            WioError: Outside a git repository or when any planned target
                already exists (file, directory, or symbolic link).
        """
        try:
            root = self.repository.root()
        except RuntimeError as error:
            raise WioError(str(error)) from error
        include_skills = not args.no_skills
        symlink_claude = include_skills and (
            args.skills_symlink_claude
            or resolve_active_harness(Log(), self.environment.get) == "claude-code"
        )
        skills = starter_skills() if include_skills else ()
        self._check_conflicts(root, skills, symlink_claude=symlink_claude)
        self._write_and_report(
            root,
            skills,
            symlink_claude=symlink_claude,
            stdio=stdio,
        )
        return 0

    def _check_absent(self, root: Path, rel_path: str) -> None:
        """Raise `WioError` when `rel_path` already exists or is a symlink."""
        target = root / rel_path
        if self.files.exists(target) or self.files.is_symlink(target):
            message = f"{rel_path} already exists; refusing to overwrite."
            raise WioError(message)

    def _check_conflicts(
        self,
        root: Path,
        skills: tuple[StarterSkill, ...],
        *,
        symlink_claude: bool,
    ) -> None:
        """Check planned config, skill, and symlink targets before writing."""
        self._check_absent(root, CONFIG_PATH)
        for skill in skills:
            self._check_absent(root, skill.path)
        if symlink_claude:
            for skill in skills:
                self._check_absent(root, f"{CLAUDE_SKILLS_DIR}/{skill.name}")

    def _write_and_report(
        self,
        root: Path,
        skills: tuple[StarterSkill, ...],
        *,
        symlink_claude: bool,
        stdio: Stdio,
    ) -> None:
        """Write config, scaffold starter skills, and create Claude symlinks."""
        self.files.write_text(root / CONFIG_PATH, minimal_config())
        stdio.stdout.write(f"Initialized {CONFIG_PATH}.\n")
        for skill in skills:
            self.files.write_text(root / skill.path, skill.content)
            stdio.stdout.write(f"Initialized {skill.path}.\n")
        if symlink_claude:
            for skill in skills:
                link_rel = f"{CLAUDE_SKILLS_DIR}/{skill.name}"
                target = _symlink_target(skill.name)
                self.files.symlink(root / link_rel, target)
                stdio.stdout.write(f"Symlinked {link_rel} -> {target.as_posix()}.\n")
