# SPDX-License-Identifier: Apache-2.0
"""Typed boundaries for `wio.lock`: snapshot, TOML codec, lock_id, and diffing."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from wio.io.ports import FileSystem
from wio.lock.ports import SkillLookup
from wio.models.config import Config
from wio.models.diagnostics import Diagnostic

type DiffKind = Literal["added", "removed", "changed"]
"""Classification of one drift entry between committed and current snapshots."""

type LockSection = Literal["config", "templates", "rules", "skills"]
"""Top-level section name in a lockfile snapshot diff."""

LOCKFILE_PATH: str
"""Repo-relative POSIX path of the workflow lockfile (`.agents/wio/wio.lock`)."""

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

def build_snapshot(
    root: Path,
    config: Config,
    files: FileSystem,
    skills: SkillLookup,
) -> LockSnapshot:
    """Snapshot config, templates, rules, and referenced project skills.

    Guarantees:
        - Templates sorted by `name`; rules sorted by `(ruleset, code)`;
          skills sorted by `name`.
        - Normalized repo-relative POSIX paths.
        - Read-only and deterministic.
    """
    ...

def serialize(snapshot: LockSnapshot) -> str:
    """Serialize `snapshot` to deterministic version-1 TOML with LF line endings.

    Guarantees:
        - Identical snapshots produce byte-identical UTF-8 strings.
    """
    ...

def parse(text: str) -> LockSnapshot:
    """Parse a version-1 lockfile TOML string into a `LockSnapshot`.

    Raises:
        WioError: If `text` is malformed TOML, has an unsupported version, or
            is missing required fields.
    """
    ...

def lock_id(text: str) -> str:
    """Compute the 12-char lower-case hex SHA-256 prefix of `text` (UTF-8)."""
    ...

def diff_snapshots(
    expected: LockSnapshot,
    actual: LockSnapshot,
) -> tuple[DiffEntry, ...]:
    """Compare committed `expected` snapshot against current `actual` snapshot.

    Returns:
        Deterministic tuple of `DiffEntry` items; empty when identical.
    """
    ...

def check_lockfile(
    root: Path,
    config: Config,
    files: FileSystem,
    skills: SkillLookup,
) -> tuple[str | None, tuple[str, ...]]:
    """Inspect `.agents/wio/wio.lock` non-blockingly for `wio context`.

    Returns:
        `(lock_id, warnings)` where `lock_id` is `None` when absent or
        unreadable, and `warnings` is empty when absent or up to date.
    """
    ...

def check_lockfile_diagnostics(
    root: Path,
    config: Config,
    files: FileSystem,
    skills: SkillLookup,
    *,
    missing_is_error: bool = False,
) -> tuple[Diagnostic, ...]:
    """Validate `.agents/wio/wio.lock` into `Diagnostic` records.

    Guarantees:
        - Returns `()` when `<root>/.agents/wio/wio.lock` does not exist and
          `missing_is_error` is `False`.
        - Returns `(Diagnostic("error", LOCKFILE_PATH,
          "Missing lockfile. Run `wio lock` to generate it."),)` when
          `<root>/.agents/wio/wio.lock` does not exist and `missing_is_error`
          is `True`.
        - Returns `(Diagnostic("error", LOCKFILE_PATH, <message>),)` when
          `.agents/wio/wio.lock` exists and fails `read_text`, UTF-8 decoding,
          or `parse(...)`.
        - Returns one `Diagnostic("error", LOCKFILE_PATH,
          f"{entry.kind}: {entry.section} {entry.key}")` per `DiffEntry` when
          `diff_snapshots(expected, actual)` is non-empty.
        - Returns `()` when the committed lockfile matches the working tree.
        - Never alters `.agents/wio/wio.lock`.
    """
    ...
