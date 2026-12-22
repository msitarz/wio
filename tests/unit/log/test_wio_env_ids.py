# SPDX-License-Identifier: Apache-2.0
"""Unit tests for unconditional `WIO_*` recording in `wio.log` (AC-5)."""

from dataclasses import replace
from pathlib import Path

from tests.fakes import FakeEnvironment
from tests.unit.fakes import (
    FakeClock,
    FakeDirectories,
    FakeRepository,
    FakeStdio,
    MemoryFileSystem,
)
from wio.log.identify import identify
from wio.log.sink import LogSink
from wio.models.config import DEFAULT_HARNESSES, Log
from wio.models.events import ContextEvent


def test_identify_always_records_wio_prefixed_variables() -> None:
    """AC-5: all set WIO_* variables appear in SessionIdentity.ids in sorted order."""
    # Given empty log.record_env_vars and WIO_AUTO, WIO_HOME, and SECRET_TOKEN set
    log = replace(Log(), record_env_vars=())
    variables = {
        "CLAUDE_CODE_SESSION_ID": "c1",
        "WIO_HOME": "/tmp/wio",
        "WIO_AUTO": "1",
        "SECRET_TOKEN": "hunter2",
    }
    environment = FakeEnvironment(Path(), variables)

    # When identify resolves the session identity
    identity = identify(DEFAULT_HARNESSES, (), log, environment, FakeStdio())

    # Then configured ids appear first, then WIO_* in sorted order, without SECRET_TOKEN
    assert tuple(identity.ids.items()) == (
        ("CLAUDE_CODE_SESSION_ID", "c1"),
        ("WIO_AUTO", "1"),
        ("WIO_HOME", "/tmp/wio"),
    )
    assert environment.prefix_reads == ["WIO_"]


def test_identify_does_not_duplicate_configured_wio_variable() -> None:
    """AC-5: a WIO_* variable in log.record_env_vars keeps its first position."""
    # Given WIO_PREFER_HARNESS configured in record_env_vars and WIO_AUTO also set
    log = replace(Log(), record_env_vars=("WIO_PREFER_HARNESS", "AI_AGENT"))
    variables = {
        "WIO_PREFER_HARNESS": "claude-code",
        "AI_AGENT": "claude",
        "WIO_AUTO": "true",
    }
    environment = FakeEnvironment(Path(), variables)

    # When identify resolves the session identity
    identity = identify(DEFAULT_HARNESSES, (), log, environment, FakeStdio())

    # Then WIO_PREFER_HARNESS appears once in its configured position before AI_AGENT
    assert tuple(identity.ids.items()) == (
        ("WIO_PREFER_HARNESS", "claude-code"),
        ("AI_AGENT", "claude"),
        ("WIO_AUTO", "true"),
    )


def test_identify_preserves_order_when_no_wio_variables_set() -> None:
    """AC-5: no WIO_* variable set preserves configured harness/env ordering."""
    # Given no WIO_* variable set in the environment
    log = replace(Log(), record_env_vars=("EXTRA_B", "EXTRA_A"))
    variables = {
        "CLAUDE_CODE_SESSION_ID": "c1",
        "EXTRA_A": "a",
        "EXTRA_B": "b",
    }
    environment = FakeEnvironment(Path(), variables)

    # When identify resolves the session identity
    identity = identify(DEFAULT_HARNESSES, (), log, environment, FakeStdio())

    # Then no WIO_* key is added and configured ordering is preserved
    assert tuple(identity.ids.items()) == (
        ("CLAUDE_CODE_SESSION_ID", "c1"),
        ("EXTRA_B", "b"),
        ("EXTRA_A", "a"),
    )


def test_log_sink_off_still_short_circuits_with_wio_auto_set() -> None:
    """AC-5: WIO_LOG='off' short-circuits before calling identify or with_prefix."""
    # Given WIO_LOG="off" alongside WIO_AUTO="1"
    environment = FakeEnvironment(Path("/w/app"), {"WIO_LOG": "off", "WIO_AUTO": "1"})
    filesystem = MemoryFileSystem()
    sink = LogSink(
        environment,
        FakeClock(1795000000.0),
        FakeDirectories(Path("/h")),
        FakeRepository(Path("/w/app")),
        filesystem,
        FakeStdio(),
        DEFAULT_HARNESSES,
        (),
        Log(),
    )
    event = ContextEvent("k3m9xq", "deliver", "architecture", "b", 1, {}, None, None)

    # When LogSink.write runs
    sink.write(event)

    # Then recording stops after reading WIO_LOG without calling with_prefix
    assert environment.reads == ["WIO_LOG"]
    assert environment.prefix_reads == []
    assert filesystem.calls == []
