# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.lock` snapshot, TOML codec, `lock_id`, diffing, and CLI."""

from argparse import ArgumentParser, Namespace
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import TextIO

import pytest

from tests.unit.config.fakes import ROOT, FakeRepository, MemoryFileSystem, make_config
from wio.errors import ConfigurationError, WioError
from wio.lock import (
    LOCKFILE_PATH,
    ConfigEntry,
    DiffEntry,
    LockCommand,
    LockSnapshot,
    LockSpec,
    RuleEntry,
    SkillEntry,
    TemplateEntry,
    build_snapshot,
    diff_snapshots,
    lock_id,
    parse,
    serialize,
)
from wio.models.config import Config, Stage
from wio.models.skill import FoundSkill


@dataclass(frozen=True)
class _FakeSkills:
    """In-memory `SkillLookup` fake."""

    skills: dict[str, FoundSkill]

    def find_skill(self, name: str) -> FoundSkill | None:
        """Return the configured `FoundSkill`, or `None` for user/missing skills."""
        return self.skills.get(name)


@dataclass(frozen=True)
class _FakeSettings:
    """In-memory `Settings` fake."""

    config: Config | None

    def load(self) -> Config:
        """Return the config or raise `ConfigurationError` when invalid."""
        if self.config is None:
            msg = "Invalid config"
            raise ConfigurationError(msg)
        return self.config


@dataclass
class _FakeStdio:
    """In-memory `Stdio` fake."""

    stdin: TextIO
    stdout: TextIO
    stderr: TextIO


def _stdio() -> tuple[_FakeStdio, StringIO, StringIO]:
    """Create a fresh `_FakeStdio` and its stdout/stderr buffers."""
    out = StringIO()
    err = StringIO()
    return (_FakeStdio(StringIO(), out, err), out, err)


def _sample_files() -> tuple[MemoryFileSystem, Config, _FakeSkills]:
    """Build a minimal in-memory repository with config, templates, rules, and skill."""
    files = MemoryFileSystem(
        {
            ROOT / ".agents/wio/config.toml": "[works]\n",
            ROOT / ".agents/wio/templates/z.md": "# Z\n",
            ROOT / ".agents/wio/templates/a.md": "# A\n",
            ROOT / ".agents/wio/rules/python/PYT002-bar.md": "bar\n",
            ROOT / ".agents/wio/rules/python/PYT001-foo.md": "foo\n",
            ROOT / ".agents/wio/rules/docs/DOC001-baz.md": "baz\n",
        }
    )
    config = make_config(
        stages={
            "s1": Stage(skill="proj-skill"),
            "s2": Stage(skill="user-skill"),
            "s3": Stage(goal="No skill"),
        }
    )
    skills = _FakeSkills(
        {"proj-skill": FoundSkill(".agents/skills/proj-skill", "a" * 64)}
    )
    return (files, config, skills)


def test_snapshot_and_serialize_are_deterministic() -> None:
    """AC-1: snapshotting and serializing twice yields byte-identical version-1 TOML."""
    # Given a repository with config, templates, rules, and project + user skills
    files, config, skills = _sample_files()

    # When build_snapshot and serialize run twice
    snap1 = build_snapshot(ROOT, config, files, skills)
    snap2 = build_snapshot(ROOT, config, files, skills)
    text1 = serialize(snap1)
    text2 = serialize(snap2)

    # Then outputs are byte-identical, sorted, and exclude user skills
    assert snap1 == snap2
    assert text1 == text2
    assert "\r\n" not in text1
    assert [t.name for t in snap1.templates] == ["a", "z"]
    assert [(r.ruleset, r.code) for r in snap1.rules] == [
        ("docs", "DOC001"),
        ("python", "PYT001"),
        ("python", "PYT002"),
    ]
    assert [s.name for s in snap1.skills] == ["proj-skill"]
    assert snap1.version == 1


def test_parse_roundtrips_serialized_snapshot_and_rejects_malformed() -> None:
    """AC-1 & AC-2: parse round-trips valid TOML and raises WioError on malformed."""
    # Given a serialized LockSnapshot and several invalid TOML inputs
    files, config, skills = _sample_files()
    snapshot = build_snapshot(ROOT, config, files, skills)
    text = serialize(snapshot)

    # When parse runs on valid and invalid inputs
    parsed = parse(text)

    # Then valid TOML round-trips identically and invalid inputs raise WioError
    assert parsed == snapshot
    for bad in (
        "not valid = [toml",
        "version = 2\n[config]\npath = 'a'\nsha256 = 'b'\n",
        "version = 1\n",
        "version = 1\n[config]\npath = 123\nsha256 = 'b'\n",
        "version = 1\ntemplates = 'bad'\n[config]\npath = 'a'\nsha256 = 'b'\n",
    ):
        with pytest.raises(WioError):
            parse(bad)


def test_diff_snapshots_detects_added_removed_and_changed_entries() -> None:
    """AC-2: diff_snapshots reports added, removed, and changed workflow entries."""
    # Given an expected snapshot and an actual snapshot with drift in every section
    expected = LockSnapshot(
        version=1,
        config=ConfigEntry(".agents/wio/config.toml", "1" * 64),
        templates=(
            TemplateEntry("kept", ".agents/wio/templates/kept.md", "2" * 64),
            TemplateEntry("old", ".agents/wio/templates/old.md", "3" * 64),
        ),
        rules=(
            RuleEntry("py", "PYT001", "a", ".agents/wio/rules/py/PYT001-a.md", "4"),
        ),
        skills=(SkillEntry("sk", ".agents/skills/sk", "5"),),
    )
    actual = LockSnapshot(
        version=1,
        config=ConfigEntry(".agents/wio/config.toml", "9" * 64),
        templates=(
            TemplateEntry("kept", ".agents/wio/templates/kept.md", "2" * 64),
            TemplateEntry("new", ".agents/wio/templates/new.md", "6" * 64),
        ),
        rules=(
            RuleEntry("py", "PYT001", "a", ".agents/wio/rules/py/PYT001-a.md", "7"),
        ),
        skills=(),
    )

    # When diff_snapshots runs
    diffs = diff_snapshots(expected, actual)

    # Then each added, removed, and changed entry is reported deterministically
    assert diffs == (
        DiffEntry("config", ".agents/wio/config.toml", "changed"),
        DiffEntry("templates", "new", "added"),
        DiffEntry("templates", "old", "removed"),
        DiffEntry("rules", "py.PYT001", "changed"),
        DiffEntry("skills", "sk", "removed"),
    )


def test_lock_id_is_12_char_lower_hex_sha256_prefix() -> None:
    """AC-3: lock_id returns a deterministic 12-char lower-case hex SHA-256 prefix."""
    # Given serialized lockfile text and a 1-byte modified variant
    text = "version = 1\n"
    modified = "version = 2\n"

    # When lock_id runs on both
    first = lock_id(text)
    second = lock_id(text)
    other = lock_id(modified)

    # Then identical text gives the same 12-char hex id and modified text differs
    assert first == second
    assert len(first) == 12
    assert first == first.lower()
    assert all(ch in "0123456789abcdef" for ch in first)
    assert first != other


def test_lock_command_write_and_check_lifecycle() -> None:
    """AC-1 & AC-2: `wio lock` writes, `wio lock check` passes then catches drift."""
    # Given a repository with workflow inputs and a LockCommand
    files, config, skills = _sample_files()
    cmd = LockCommand(FakeRepository(), files, _FakeSettings(config), skills)
    lock_path = Path(ROOT) / LOCKFILE_PATH

    # When `wio lock check` runs before lockfile exists
    s_missing, out_missing, err_missing = _stdio()
    rc_missing = cmd.run(Namespace(lock_command="check", json=False), s_missing)

    # Then it exits 1 with a missing-lockfile diagnostic on stdout and empty stderr
    assert rc_missing == 1
    assert out_missing.getvalue() == (
        "error: .agents/wio/wio.lock: Missing lockfile. "
        "Run `wio lock` to generate it.\n"
    )
    assert err_missing.getvalue() == ""

    # When `wio lock check --json` runs before lockfile exists
    s_missing_json, out_missing_json, err_missing_json = _stdio()
    rc_missing_json = cmd.run(
        Namespace(lock_command="check", json=True), s_missing_json
    )

    # Then it exits 1 with a one-element JSON array on stdout and empty stderr
    assert rc_missing_json == 1
    assert err_missing_json.getvalue() == ""
    assert out_missing_json.getvalue() == (
        '[{"severity": "error", "where": ".agents/wio/wio.lock", '
        '"message": "Missing lockfile. Run `wio lock` to generate it."}]\n'
    )

    # When `wio lock` runs and then `wio lock check` runs in text and JSON modes
    s_write, _, _ = _stdio()
    rc_write = cmd.run(Namespace(lock_command=None), s_write)
    s_ok, out_ok, err_ok = _stdio()
    rc_ok = cmd.run(Namespace(lock_command="check", json=False), s_ok)
    s_ok_json, out_ok_json, err_ok_json = _stdio()
    rc_ok_json = cmd.run(Namespace(lock_command="check", json=True), s_ok_json)

    # Then lockfile is written and check exits 0 with clean pass banners on stdout
    assert rc_write == 0
    assert files.exists(lock_path)
    assert (rc_ok, out_ok.getvalue(), err_ok.getvalue()) == (
        0,
        "The lockfile passes.\n",
        "",
    )
    assert (rc_ok_json, out_ok_json.getvalue(), err_ok_json.getvalue()) == (
        0,
        "[]\n",
        "",
    )

    # When a template changes and `wio lock check` runs again
    files.write_text(ROOT / ".agents/wio/templates/a.md", "# A modified\n")
    s_drift, out_drift, err_drift = _stdio()
    rc_drift = cmd.run(Namespace(lock_command="check", json=False), s_drift)

    # Then check exits 1 and prints the diagnostic on stdout with empty stderr
    assert rc_drift == 1
    assert out_drift.getvalue() == "error: .agents/wio/wio.lock: changed: templates a\n"
    assert err_drift.getvalue() == ""

    # When the lockfile is malformed and `wio lock check` runs
    files.write_text(lock_path, "bad = [toml")
    s_bad, out_bad, err_bad = _stdio()
    rc_bad = cmd.run(Namespace(lock_command="check", json=False), s_bad)

    # Then check exits 1 and prints the diagnostic on stdout with empty stderr
    assert rc_bad == 1
    assert out_bad.getvalue().startswith("error: .agents/wio/wio.lock: ")
    assert "Malformed lockfile" in out_bad.getvalue()
    assert err_bad.getvalue() == ""


def test_lock_spec_configures_check_json_flag() -> None:
    """AC-1: `LockSpec.configure` registers `--json` defaulting to `False`."""
    # Given an argument parser configured by LockSpec
    parser = ArgumentParser()
    LockSpec().configure(parser)

    # When `check` is parsed with and without `--json`
    default_args = parser.parse_args(["check"])
    json_args = parser.parse_args(["check", "--json"])

    # Then `--json` defaults to False and is True when passed
    assert (default_args.lock_command, default_args.json) == ("check", False)
    assert (json_args.lock_command, json_args.json) == ("check", True)


def test_lock_command_does_not_write_when_config_is_invalid() -> None:
    """AC-1: invalid config fails and never writes `.agents/wio/wio.lock`."""
    # Given a LockCommand whose settings raise ConfigurationError
    files, _, skills = _sample_files()
    cmd = LockCommand(FakeRepository(), files, _FakeSettings(None), skills)
    stdio, _, _ = _stdio()

    # When `wio lock` runs
    with pytest.raises(ConfigurationError):
        cmd.run(Namespace(lock_command=None), stdio)

    # Then `.agents/wio/wio.lock` is not created
    assert not files.exists(ROOT / LOCKFILE_PATH)
