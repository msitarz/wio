# SPDX-License-Identifier: Apache-2.0
"""Build a deterministic `LockSnapshot` from the working tree."""

from typing import TYPE_CHECKING

from wio.formats.digest import rule_hash
from wio.lock.models import (
    ConfigEntry,
    LockSnapshot,
    RuleEntry,
    SkillEntry,
    TemplateEntry,
)

if TYPE_CHECKING:
    from pathlib import Path

    from wio.io.ports import FileSystem
    from wio.lock.ports import SkillLookup
    from wio.models.config import Config

_CONFIG_REL = ".agents/wio/config.toml"
_DEFAULT_RULES_DIR = ".agents/wio/rules"


def build_snapshot(
    root: Path,
    config: Config,
    files: FileSystem,
    skills: SkillLookup,
) -> LockSnapshot:
    """Snapshot config, templates, rules, and referenced project skills.

    Args:
        root: Repository root directory.
        config: Validated project configuration.
        files: Read-only filesystem port.
        skills: Project skill lookup port.

    Returns:
        Deterministic version-1 `LockSnapshot`.
    """
    return LockSnapshot(
        version=1,
        config=_config_entry(root, files),
        templates=_template_entries(root, config, files),
        rules=_rule_entries(root, files),
        skills=_skill_entries(config, skills),
    )


def _config_entry(root: Path, files: FileSystem) -> ConfigEntry:
    """Hash `.agents/wio/config.toml`."""
    return ConfigEntry(
        path=_CONFIG_REL,
        sha256=rule_hash(files.read_bytes(root / _CONFIG_REL)),
    )


def _md_files(directory: Path, files: FileSystem) -> list[Path]:
    """Return regular `.md` files directly inside `directory`."""
    if not files.is_dir(directory):
        return []
    return [
        entry
        for entry in files.list_dir(directory)
        if not files.is_symlink(entry)
        and files.is_file(entry)
        and entry.suffix == ".md"
    ]


def _template_entries(
    root: Path,
    config: Config,
    files: FileSystem,
) -> tuple[TemplateEntry, ...]:
    """Collect and sort template entries by `name`."""
    entries = [
        TemplateEntry(
            name=path.stem,
            path=path.relative_to(root).as_posix(),
            sha256=rule_hash(files.read_bytes(path)),
        )
        for path in _md_files(root / config.templates.dir, files)
    ]
    return tuple(sorted(entries, key=lambda item: item.name))


def _split_rule_stem(stem: str) -> tuple[str, str]:
    """Split a rule filename stem into `(code, name)` on the first hyphen."""
    code, _, name = stem.partition("-")
    return (code, name)


def _ruleset_entries(
    root: Path,
    ruleset_dir: Path,
    files: FileSystem,
) -> list[RuleEntry]:
    """Collect all rule entries in one ruleset directory."""
    ruleset = ruleset_dir.name
    entries: list[RuleEntry] = []
    for path in _md_files(ruleset_dir, files):
        code, name = _split_rule_stem(path.stem)
        entries.append(
            RuleEntry(
                ruleset=ruleset,
                code=code,
                name=name,
                path=path.relative_to(root).as_posix(),
                sha256=rule_hash(files.read_bytes(path)),
            )
        )
    return entries


def _ruleset_dirs(root: Path, files: FileSystem) -> list[Path]:
    """Collect ruleset directories under `.agents/wio/rules`."""
    default_dir = root / _DEFAULT_RULES_DIR
    if not files.is_dir(default_dir):
        return []
    return [
        sub
        for sub in files.list_dir(default_dir)
        if not files.is_symlink(sub) and files.is_dir(sub)
    ]


def _rule_entries(
    root: Path,
    files: FileSystem,
) -> tuple[RuleEntry, ...]:
    """Collect and sort rule entries across all rulesets by `(ruleset, code)`."""
    entries = [
        entry
        for sub in _ruleset_dirs(root, files)
        for entry in _ruleset_entries(root, sub, files)
    ]
    return tuple(sorted(entries, key=lambda item: (item.ruleset, item.code)))


def _skill_entries(
    config: Config,
    skills: SkillLookup,
) -> tuple[SkillEntry, ...]:
    """Collect and sort project skills referenced by stages by `name`."""
    names = sorted(
        {stage.skill for stage in config.stages.values() if stage.skill is not None}
    )
    entries: list[SkillEntry] = []
    for name in names:
        found = skills.find_skill(name)
        if found is not None:
            entries.append(
                SkillEntry(name=name, path=found.directory, sha256=found.files_hash)
            )
    return tuple(entries)
