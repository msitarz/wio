# SPDX-License-Identifier: Apache-2.0
"""Unit tests for lockfile drift warnings and `lock_id` recording in `wio context`."""

import json
from argparse import Namespace
from dataclasses import dataclass
from io import StringIO
from typing import TYPE_CHECKING, TextIO
lazy from pathlib import Path

if TYPE_CHECKING:
    from collections.abc import Mapping

from tests.unit.config.fakes import ROOT, FakeRepository, MemoryFileSystem, make_config
from wio.context import Compiled, ContextCommand, Services
from wio.formats.event_lines import decode_lines, encode_line
from wio.lock.api import (
    LOCKFILE_PATH,
    build_snapshot,
    check_lockfile,
    lock_id,
    serialize,
)
from wio.models.bundle import CompiledBundle
from wio.models.events import ContextEvent, Envelope, Event
from wio.models.frozen import freeze
lazy from wio.models.config import Config
lazy from wio.models.skill import FoundSkill


@dataclass(frozen=True)
class _FakeLock:
    """In-memory `LockChecker` returning fixed `(lock_id, warnings)`."""

    lid: str | None
    warnings: tuple[str, ...]

    def check(self) -> tuple[str | None, tuple[str, ...]]:
        """Return configured lock id and warnings."""
        return (self.lid, self.warnings)


@dataclass(frozen=True)
class _FakeEnv:
    """Minimal `Environment` fake."""

    def get(self, name: str) -> str | None:
        """Return `None` for any environment variable."""
        del name
        return None

    def working_directory(self) -> Path:
        """Return repository root."""
        return ROOT

    def with_prefix(self, prefix: str) -> Mapping[str, str]:
        """Return an empty mapping."""
        del prefix
        return {}


@dataclass(frozen=True)
class _FakeDirs:
    """Minimal `Directories` fake."""

    def wio_home(self) -> Path:
        """Return a synthetic wio home directory."""
        return ROOT / ".wio"

    def temp_dir(self) -> Path:
        """Return a synthetic temp directory."""
        return ROOT / ".tmp"


@dataclass(frozen=True)
class _FakeSettings:
    """Minimal `Settings` fake."""

    config: Config

    def load(self) -> Config:
        """Return configured `Config`."""
        return self.config


@dataclass
class _FakeSink:
    """In-memory `EventSink` capturing written events."""

    events: list[Event]

    def write(self, event: Event) -> None:
        """Append `event`."""
        self.events.append(event)


@dataclass(frozen=True)
class _FakeReviewed:
    """Minimal `ReviewedCommit` fake."""

    def find(self, action: str, stage: str) -> str | None:
        """Return `None`."""
        del action, stage
        return None


@dataclass
class _FakeStdio:
    """In-memory `Stdio` fake."""

    stdin: TextIO
    stdout: TextIO
    stderr: TextIO


@dataclass(frozen=True)
class _FakeSkills:
    """Minimal `SkillLookup` fake."""

    def find_skill(self, name: str) -> FoundSkill | None:
        """Return `None`."""
        del name
        return None


def _run_context(
    lock: _FakeLock,
) -> tuple[int, str, str, list[Event]]:
    """Run `ContextCommand` with a minimal bundle and `lock` checker."""
    sink = _FakeSink([])
    services = Services(
        repository=FakeRepository(),
        files=MemoryFileSystem({}),
        environment=_FakeEnv(),
        directories=_FakeDirs(),
        settings=_FakeSettings(make_config()),
        events=sink,
        reviewed=_FakeReviewed(),
        lock=lock,
    )
    bundle = CompiledBundle(
        id="abc123def456",
        text="bundle text\n",
        size=12,
        rules=freeze({}),
    )
    cmd = ContextCommand(services, lambda _w, _a, _s: Compiled(bundle, ()))
    out = StringIO()
    err = StringIO()
    rc = cmd.run(
        Namespace(work="abc123", action="deliver", stage="architecture", output=False),
        _FakeStdio(StringIO(), out, err),
    )
    return (rc, out.getvalue(), err.getvalue(), sink.events)


def test_context_silent_when_lockfile_absent_or_up_to_date() -> None:
    """AC-1: no lockfile warning is emitted when lockfile is absent or matches tree."""
    # Given a ContextCommand with a LockChecker returning no warnings
    # When ContextCommand.run executes for absent and up-to-date lockfiles
    rc1, out1, err1, ev1 = _run_context(_FakeLock(None, ()))
    rc2, out2, err2, ev2 = _run_context(_FakeLock("0123456789ab", ()))

    # Then both succeed silently and record lock_id only when present
    assert (rc1, out1, err1) == (0, "bundle text\n", "")
    assert (rc2, out2, err2) == (0, "bundle text\n", "")
    assert isinstance(ev1[0], ContextEvent)
    assert ev1[0].lock_id is None
    assert isinstance(ev2[0], ContextEvent)
    assert ev2[0].lock_id == "0123456789ab"


def test_context_warns_without_blocking_on_drift_or_malformed_lockfile() -> None:
    """AC-1: drift or malformed lockfile emits a warning and still returns 0."""
    # Given a repository with a drifted lockfile and a malformed lockfile
    files = MemoryFileSystem(
        {
            ROOT / ".agents/wio/config.toml": "[works]\n",
            ROOT / ".agents/wio/templates/a.md": "# A\n",
        }
    )
    cfg = make_config()
    text = serialize(build_snapshot(ROOT, cfg, files, _FakeSkills()))
    expected_id = lock_id(text)
    files.write_text(ROOT / LOCKFILE_PATH, text)

    # When check_lockfile runs on up-to-date, drifted, and malformed lockfiles
    ok_id, ok_warn = check_lockfile(ROOT, cfg, files, _FakeSkills())
    files.write_text(ROOT / ".agents/wio/templates/a.md", "# A changed\n")
    drift_id, drift_warn = check_lockfile(ROOT, cfg, files, _FakeSkills())
    files.write_text(ROOT / LOCKFILE_PATH, "bad = [toml")
    bad_id, bad_warn = check_lockfile(ROOT, cfg, files, _FakeSkills())
    rc, out, err, _ = _run_context(_FakeLock(drift_id, drift_warn))

    # Then drift and malformed produce warnings while ContextCommand still returns 0
    assert (ok_id, ok_warn) == (expected_id, ())
    assert drift_id == expected_id
    assert len(drift_warn) == 1
    assert "templates a" in drift_warn[0]
    assert bad_id is None
    assert len(bad_warn) == 1
    assert rc == 0
    assert out == "bundle text\n"
    assert "warning: Lockfile" in err


def test_context_event_records_lock_id_when_present_and_omits_when_absent() -> None:
    """AC-2: `context` event includes `lock_id` when valid and omits it when absent."""
    # Given a ContextEvent with lock_id set and another with lock_id=None
    env = Envelope(
        time=1.0,
        directory="/repo",
        harness=None,
        session=None,
        parent=None,
        root=None,
        matches=(),
        ids=freeze({}),
    )
    with_lock = ContextEvent(
        work="abc123",
        action="deliver",
        stage="architecture",
        bundle="b" * 12,
        size=10,
        rules=freeze({}),
        start=None,
        dirty=None,
        lock_id="0123456789ab",
    )
    without_lock = ContextEvent(
        work="abc123",
        action="deliver",
        stage="architecture",
        bundle="b" * 12,
        size=10,
        rules=freeze({}),
        start=None,
        dirty=None,
        lock_id=None,
    )

    # When encoded and decoded via event_lines
    line_with = encode_line(env, with_lock)
    line_without = encode_line(env, without_lock)
    decoded = decode_lines(line_with + line_without)

    # Then lock_id is preserved when present and omitted from JSON when None
    assert json.loads(line_with)["lock_id"] == "0123456789ab"
    assert "lock_id" not in json.loads(line_without)
    assert decoded.entries[0].event == with_lock
    assert decoded.entries[1].event == without_lock
