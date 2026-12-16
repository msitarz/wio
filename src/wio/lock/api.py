# SPDX-License-Identifier: Apache-2.0
"""Public API facade for `wio.lock`."""

from typing import TYPE_CHECKING

from wio.errors import WioError
from wio.formats.digest import rule_hash
from wio.lock.codec import parse, serialize
from wio.lock.diff import diff_snapshots
from wio.lock.models import (
    LOCKFILE_PATH,
    ConfigEntry,
    DiffEntry,
    DiffKind,
    LockSnapshot,
    RuleEntry,
    SkillEntry,
    TemplateEntry,
)
from wio.lock.snapshot import build_snapshot

if TYPE_CHECKING:
    from pathlib import Path

    from wio.io.ports import FileSystem
    from wio.lock.ports import SkillLookup
    from wio.models.config import Config
    from wio.models.diagnostics import Diagnostic


def lock_id(text: str) -> str:
    """Compute the 12-char lower-case hex SHA-256 prefix of `text` (UTF-8).

    Args:
        text: Serialized UTF-8 lockfile text.

    Returns:
        First 12 lower-case hexadecimal digits of the SHA-256 digest.
    """
    return rule_hash(text.encode("utf-8"))[:12]


def check_lockfile(
    root: Path,
    config: Config,
    files: FileSystem,
    skills: SkillLookup,
) -> tuple[str | None, tuple[str, ...]]:
    """Inspect `.agents/wio/wio.lock` non-blockingly for `wio context`.

    Args:
        root: Repository root directory.
        config: Validated project configuration.
        files: Read-only filesystem port.
        skills: Project skill lookup port.

    Returns:
        `(lock_id, warnings)` where `lock_id` is `None` when the lockfile is
        absent or unreadable, and `warnings` is empty when absent or up to date.
    """
    lock_path = root / LOCKFILE_PATH
    if not files.exists(lock_path):
        return (None, ())
    try:
        text = files.read_text(lock_path)
        expected = parse(text)
    except (OSError, UnicodeDecodeError, WioError) as error:
        return (None, (f"Could not read `{LOCKFILE_PATH}`: {error}",))
    lid = lock_id(text)
    actual = build_snapshot(root, config, files, skills)
    diffs = diff_snapshots(expected, actual)
    if not diffs:
        return (lid, ())
    summary = ", ".join(f"{d.kind} {d.section} {d.key}" for d in diffs)
    return (
        lid,
        (f"Lockfile `{LOCKFILE_PATH}` is out of sync ({summary}); run `wio lock`.",),
    )


def check_lockfile_diagnostics(
    root: Path,
    config: Config,
    files: FileSystem,
    skills: SkillLookup,
) -> tuple[Diagnostic, ...]:
    """Validate `.agents/wio/wio.lock` into `Diagnostic` records for `wio check`.

    Args:
        root: Repository root directory.
        config: Validated project configuration.
        files: Read-only filesystem port.
        skills: Project skill lookup port.

    Returns:
        Diagnostics emitted by lockfile validation (stubbed to `()` during
        wiring).
    """
    del root, config, files, skills
    return ()


__all__ = [
    "LOCKFILE_PATH",
    "ConfigEntry",
    "DiffEntry",
    "DiffKind",
    "LockSnapshot",
    "RuleEntry",
    "SkillEntry",
    "TemplateEntry",
    "build_snapshot",
    "check_lockfile",
    "check_lockfile_diagnostics",
    "diff_snapshots",
    "lock_id",
    "parse",
    "serialize",
]
