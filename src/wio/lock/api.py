# SPDX-License-Identifier: Apache-2.0
"""Core data models and functions for `wio.lock`."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from wio.formats.digest import rule_hash

if TYPE_CHECKING:
    from pathlib import Path

    from wio.io.ports import FileSystem
    from wio.lock.ports import SkillLookup
    from wio.models.config import Config

type DiffKind = Literal["added", "removed", "changed"]
"""Classification of one drift entry between committed and current snapshots."""

LOCKFILE_PATH = ".agents/wio/wio.lock"


@dataclass(frozen=True)
class ConfigEntry:
    """Locked identity of `.agents/wio/config.toml`.

    Attributes:
        path: Repo-relative POSIX path.
        sha256: Lower-case hex SHA-256 of the file bytes.
    """

    path: str
    sha256: str


@dataclass(frozen=True)
class TemplateEntry:
    """Locked identity of one template file.

    Attributes:
        name: Template name (stem without `.md`).
        path: Repo-relative POSIX path.
        sha256: Lower-case hex SHA-256 of the file bytes.
    """

    name: str
    path: str
    sha256: str


@dataclass(frozen=True)
class RuleEntry:
    """Locked identity of one rule file in a configured ruleset.

    Attributes:
        ruleset: Ruleset directory name.
        code: Rule code prefix (e.g. `PYT001`).
        name: Rule slug after the code prefix.
        path: Repo-relative POSIX path.
        sha256: Lower-case hex SHA-256 of the file bytes.
    """

    ruleset: str
    code: str
    name: str
    path: str
    sha256: str


@dataclass(frozen=True)
class SkillEntry:
    """Locked identity of one project skill referenced by a stage.

    Attributes:
        name: Skill name.
        path: Repo-relative POSIX directory path.
        sha256: Lower-case hex SHA-256 over all regular files in the skill.
    """

    name: str
    path: str
    sha256: str


@dataclass(frozen=True)
class LockSnapshot:
    """Complete deterministic snapshot of a repository's workflow inputs.

    Attributes:
        version: Schema version (`1`).
        config: Locked config entry.
        templates: Template entries sorted by `name`.
        rules: Rule entries sorted by `(ruleset, code)`.
        skills: Project skill entries sorted by `name`.
    """

    version: int
    config: ConfigEntry
    templates: tuple[TemplateEntry, ...]
    rules: tuple[RuleEntry, ...]
    skills: tuple[SkillEntry, ...]


@dataclass(frozen=True)
class DiffEntry:
    """One difference between a committed lockfile and the current working tree.

    Attributes:
        section: Section name (`"config"`, `"templates"`, `"rules"`, `"skills"`).
        key: Stable entry identifier within `section`.
        kind: `"added"`, `"removed"`, or `"changed"`.
    """

    section: str
    key: str
    kind: DiffKind


def lock_id(text: str) -> str:
    """Compute the 12-char lower-case hex SHA-256 prefix of `text` (UTF-8).

    Args:
        text: Serialized UTF-8 lockfile text.

    Returns:
        First 12 lower-case hexadecimal digits of the SHA-256 digest.
    """
    return rule_hash(text.encode("utf-8"))[:12]


def build_snapshot(
    root: Path,
    config: Config,
    files: FileSystem,
    skills: SkillLookup,
) -> LockSnapshot:
    """Snapshot config, templates, rules, and referenced project skills."""
    raise NotImplementedError


def serialize(snapshot: LockSnapshot) -> str:
    """Serialize `snapshot` to deterministic version-1 TOML with LF line endings."""
    raise NotImplementedError


def parse(text: str) -> LockSnapshot:
    """Parse a version-1 lockfile TOML string into a `LockSnapshot`."""
    raise NotImplementedError


def diff_snapshots(
    expected: LockSnapshot,
    actual: LockSnapshot,
) -> tuple[DiffEntry, ...]:
    """Compare committed `expected` snapshot against current `actual` snapshot."""
    raise NotImplementedError
