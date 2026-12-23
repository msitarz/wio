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
    LockSection,
    LockSnapshot,
    RuleEntry,
    SkillEntry,
    TemplateEntry,
)
from wio.lock.snapshot import build_snapshot
from wio.models.diagnostics import Diagnostic

if TYPE_CHECKING:
    from pathlib import Path

    from wio.io.ports import FileSystem
    from wio.lock.ports import SkillLookup
    from wio.models.config import Config


def lock_id(text: str) -> str:
    """Compute the 12-char lower-case hex SHA-256 prefix of `text` (UTF-8).

    Args:
        text: Serialized UTF-8 lockfile text.

    Returns:
        First 12 lower-case hexadecimal digits of the SHA-256 digest.
    """
    return rule_hash(text.encode("utf-8"))[:12]


def _read_lockfile(
    root: Path, files: FileSystem
) -> tuple[str, LockSnapshot] | str | None:
    """Read and parse `.agents/wio/wio.lock`, returning `None` if absent or error text.

    Args:
        root: Repository root directory.
        files: Read-only filesystem port.

    Returns:
        `(text, snapshot)` on success, an error message string on read or parse
        failure, or `None` when `.agents/wio/wio.lock` does not exist.
    """
    lock_path = root / LOCKFILE_PATH
    if not files.exists(lock_path):
        return None
    try:
        text = files.read_text(lock_path)
        return (text, parse(text))
    except (OSError, UnicodeDecodeError, WioError) as error:
        return str(error)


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
    match _read_lockfile(root, files):
        case None:
            return (None, ())
        case str(error):
            return (None, (f"Could not read `{LOCKFILE_PATH}`: {error}",))
        case (text, expected):
            lid = lock_id(text)
            actual = build_snapshot(root, config, files, skills)
            diffs = diff_snapshots(expected, actual)
            if not diffs:
                return (lid, ())
            summary = ", ".join(f"{d.kind} {d.section} {d.key}" for d in diffs)
            hint = f"Lockfile `{LOCKFILE_PATH}` is out of sync ({summary})"
            return (lid, (f"{hint}; run `wio lock`.",))


def check_lockfile_diagnostics(
    root: Path,
    config: Config,
    files: FileSystem,
    skills: SkillLookup,
    *,
    missing_is_error: bool = False,
) -> tuple[Diagnostic, ...]:
    """Validate `.agents/wio/wio.lock` into `Diagnostic` records.

    Args:
        root: Repository root directory.
        config: Validated project configuration.
        files: Read-only filesystem port.
        skills: Project skill lookup port.
        missing_is_error: When `True`, emit an `error` `Diagnostic` if
            `.agents/wio/wio.lock` does not exist; when `False`, return `()`.

    Returns:
        Empty tuple when `.agents/wio/wio.lock` is up to date (or absent with
        `missing_is_error=False`), a single `error` `Diagnostic` when absent
        with `missing_is_error=True` or on read/parse failure, or one `error`
        `Diagnostic` per `DiffEntry` on snapshot drift.
    """
    match _read_lockfile(root, files):
        case None if missing_is_error:
            msg = "Missing lockfile. Run `wio lock` to generate it."
            return (Diagnostic("error", LOCKFILE_PATH, msg),)
        case None:
            return ()
        case str(error):
            return (Diagnostic("error", LOCKFILE_PATH, error),)
        case (_, expected):
            actual = build_snapshot(root, config, files, skills)
            diffs = diff_snapshots(expected, actual)
            return tuple(
                Diagnostic(
                    "error",
                    LOCKFILE_PATH,
                    f"{entry.kind}: {entry.section} {entry.key}",
                )
                for entry in diffs
            )


__all__ = [
    "LOCKFILE_PATH",
    "ConfigEntry",
    "DiffEntry",
    "DiffKind",
    "LockSection",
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
