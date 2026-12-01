# SPDX-License-Identifier: Apache-2.0
"""Public API facade for `wio.lock`."""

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


def lock_id(text: str) -> str:
    """Compute the 12-char lower-case hex SHA-256 prefix of `text` (UTF-8).

    Args:
        text: Serialized UTF-8 lockfile text.

    Returns:
        First 12 lower-case hexadecimal digits of the SHA-256 digest.
    """
    return rule_hash(text.encode("utf-8"))[:12]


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
    "diff_snapshots",
    "lock_id",
    "parse",
    "serialize",
]
