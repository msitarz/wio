# SPDX-License-Identifier: Apache-2.0
"""Deterministic TOML serializer and parser for `.agents/wio/wio.lock`."""

from typing import TYPE_CHECKING

from wio.errors import WioError
from wio.formats import decode_toml, encode_toml
from wio.formats.errors import TomlSyntaxError
from wio.lock.models import (
    ConfigEntry,
    LockSnapshot,
    RuleEntry,
    SkillEntry,
    TemplateEntry,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


def serialize(snapshot: LockSnapshot) -> str:
    """Serialize `snapshot` to deterministic version-1 TOML with LF line endings.

    Args:
        snapshot: The workflow snapshot to encode.

    Returns:
        Deterministic UTF-8 TOML text ending with LF.
    """
    data: dict[str, object] = {
        "version": snapshot.version,
        "config": {
            "path": snapshot.config.path,
            "sha256": snapshot.config.sha256,
        },
    }
    data.update({key: rows for key, rows in _sections(snapshot) if rows})
    return encode_toml(data).replace("\r\n", "\n")


def _sections(
    snapshot: LockSnapshot,
) -> tuple[tuple[str, list[dict[str, str]]], ...]:
    """Build the ordered array-of-tables sections of `snapshot`."""
    return (
        (
            "templates",
            [
                {"name": t.name, "path": t.path, "sha256": t.sha256}
                for t in snapshot.templates
            ],
        ),
        (
            "rules",
            [
                {
                    "ruleset": r.ruleset,
                    "code": r.code,
                    "name": r.name,
                    "path": r.path,
                    "sha256": r.sha256,
                }
                for r in snapshot.rules
            ],
        ),
        (
            "skills",
            [
                {"name": s.name, "path": s.path, "sha256": s.sha256}
                for s in snapshot.skills
            ],
        ),
    )


def parse(text: str) -> LockSnapshot:
    """Parse a version-1 lockfile TOML string into a `LockSnapshot`.

    Args:
        text: Raw UTF-8 lockfile text.

    Returns:
        Parsed `LockSnapshot`.

    Raises:
        WioError: If `text` is malformed TOML, has an unsupported version, or
            is missing required fields.
    """
    try:
        raw = decode_toml(text)
    except TomlSyntaxError as error:
        msg = f"Malformed lockfile TOML: {error}"
        raise WioError(msg) from error
    version = raw.get("version")
    if version != 1 or isinstance(version, bool):
        msg = f"Unsupported lockfile version: {version!r} (expected 1)."
        raise WioError(msg)
    return LockSnapshot(
        version=1,
        config=_parse_config(raw.get("config")),
        templates=tuple(
            _parse_template(item) for item in _table_list(raw, "templates")
        ),
        rules=tuple(_parse_rule(item) for item in _table_list(raw, "rules")),
        skills=tuple(_parse_skill(item) for item in _table_list(raw, "skills")),
    )


def _str_field(mapping: Mapping[str, object], key: str, section: str) -> str:
    """Read a required string field from `mapping` or raise `WioError`."""
    value = mapping.get(key)
    if not isinstance(value, str):
        msg = f"Lockfile `{section}` is missing string field `{key}`."
        raise WioError(msg)
    return value


def _table_list(raw: Mapping[str, object], key: str) -> list[Mapping[str, object]]:
    """Read an optional list of tables from `raw` or raise `WioError`."""
    items = raw.get(key, [])
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        msg = f"Lockfile `{key}` must be a list of tables."
        raise WioError(msg)
    return items


def _parse_config(value: object) -> ConfigEntry:
    """Parse the `[config]` table."""
    if not isinstance(value, dict):
        msg = "Lockfile is missing `[config]` table."
        raise WioError(msg)
    return ConfigEntry(
        path=_str_field(value, "path", "config"),
        sha256=_str_field(value, "sha256", "config"),
    )


def _parse_template(item: Mapping[str, object]) -> TemplateEntry:
    """Parse one `[[templates]]` entry."""
    return TemplateEntry(
        name=_str_field(item, "name", "templates"),
        path=_str_field(item, "path", "templates"),
        sha256=_str_field(item, "sha256", "templates"),
    )


def _parse_rule(item: Mapping[str, object]) -> RuleEntry:
    """Parse one `[[rules]]` entry."""
    return RuleEntry(
        ruleset=_str_field(item, "ruleset", "rules"),
        code=_str_field(item, "code", "rules"),
        name=_str_field(item, "name", "rules"),
        path=_str_field(item, "path", "rules"),
        sha256=_str_field(item, "sha256", "rules"),
    )


def _parse_skill(item: Mapping[str, object]) -> SkillEntry:
    """Parse one `[[skills]]` entry."""
    return SkillEntry(
        name=_str_field(item, "name", "skills"),
        path=_str_field(item, "path", "skills"),
        sha256=_str_field(item, "sha256", "skills"),
    )
