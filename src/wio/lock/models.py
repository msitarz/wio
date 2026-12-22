# SPDX-License-Identifier: Apache-2.0
"""Immutable data models for `wio.lock`."""

from dataclasses import dataclass
from typing import Literal

type DiffKind = Literal["added", "removed", "changed"]
"""Classification of one drift entry between committed and current snapshots."""

type LockSection = Literal["config", "templates", "rules", "skills"]
"""Top-level section name in a lockfile snapshot diff."""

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

    section: LockSection
    key: str
    kind: DiffKind
