# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.next.command`."""

from argparse import Namespace
from dataclasses import dataclass, field
from io import StringIO
from pathlib import Path
from typing import TYPE_CHECKING, TextIO

import pytest

from tests.fakes import FakeEnvironment
from tests.unit.next.test_history import _FakeHistory
from wio.errors import WioError
from wio.models.config import Action, Config, Stage
from wio.models.frozen import freeze
from wio.next.command import NextCommand
from wio.next.state import WorkSummary

if TYPE_CHECKING:
    from collections.abc import Sequence


@dataclass
class _FakeSettings:
    """In-memory `Settings` double."""

    config: Config

    def load(self) -> Config:
        """Return the configured `Config`."""
        return self.config


@dataclass
class _FakeWorks:
    """In-memory `WorkSource` double."""

    items: Sequence[WorkSummary] = field(default_factory=tuple)

    def load(self) -> Sequence[WorkSummary]:
        """Return the configured `WorkSummary` items."""
        return self.items


@dataclass
class _FakeStdio:
    """In-memory `Stdio` double."""

    stdin: TextIO = field(default_factory=StringIO)
    stdout: TextIO = field(default_factory=StringIO)
    stderr: TextIO = field(default_factory=StringIO)


def _config() -> Config:
    """Build a minimal config for command tests."""
    return Config(
        actions=freeze({"define": Action(description="Define")}),
        stages=freeze({"define": Stage(goal="Define")}),
    )


def test_command_lists_ready_works() -> None:
    """Running `NextCommand` with no work id prints all ready Works and exits 0."""
    # Given one ready Work and empty history
    work = WorkSummary("aaa111", "Title", None, (), freeze({"define": ("define",)}))
    cmd = NextCommand(_FakeSettings(_config()), _FakeHistory(), _FakeWorks((work,)))
    stdio = _FakeStdio()

    # When `wio next` runs
    code = cmd.run(Namespace(work=None, json=False), stdio)

    # Then it exits 0 and prints the context command
    assert code == 0
    assert isinstance(stdio.stdout, StringIO)
    assert "wio context aaa111 define define" in stdio.stdout.getvalue()


def test_command_unknown_work_raises_wio_error() -> None:
    """Running `NextCommand` with an unknown work id raises `WioError`."""
    # Given no active Works
    cmd = NextCommand(_FakeSettings(_config()), _FakeHistory(), _FakeWorks(()))
    stdio = _FakeStdio()

    # When `wio next nosuch` runs
    # Then a WioError is raised
    with pytest.raises(WioError, match="nosuch"):
        cmd.run(Namespace(work="nosuch", json=False), stdio)


def test_command_reads_wio_auto_from_wired_environment() -> None:
    """`NextCommand` reads `WIO_AUTO` through its wired `Environment` port."""
    # Given a NextCommand wired with an Environment where WIO_AUTO is unset
    environment = FakeEnvironment(Path(), {})
    work = WorkSummary("aaa111", "Title", None, (), freeze({"define": ("define",)}))
    cmd = NextCommand(
        _FakeSettings(_config()), _FakeHistory(), _FakeWorks((work,)), environment
    )
    stdio = _FakeStdio()

    # When `wio next` runs
    code = cmd.run(Namespace(work=None, json=False), stdio)

    # Then it exits 0 and read WIO_AUTO through the port
    assert code == 0
    assert environment.reads == ["WIO_AUTO"]
