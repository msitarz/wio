# SPDX-License-Identifier: Apache-2.0
"""Tests of subprocess environment handling in `scripts.post_edit.runner`."""

import stat
import sys
from typing import TYPE_CHECKING

from scripts.post_edit.runner import run_subprocess

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def _make_fake_venv_tool(tmp_path: Path) -> tuple[Path, Path]:
    """Create a minimal PEP 405 venv with an executable that prints `PATH`."""
    venv = tmp_path / ".venv"
    bin_dir = venv / "bin"
    bin_dir.mkdir(parents=True)
    (venv / "pyvenv.cfg").write_text("home = /usr/bin\n")
    tool = bin_dir / "rumdl"
    tool.write_text('#!/bin/sh\nprintf "%s" "$PATH"\n')
    tool.chmod(tool.stat().st_mode | stat.S_IXUSR)
    return bin_dir, tool


def test_venv_binary_prepends_bin_directory_to_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Invoking a PEP 405 venv binary puts its `bin` directory first in `PATH`."""
    # Given a fake virtual environment with a `pyvenv.cfg` and an executable tool
    bin_dir, tool = _make_fake_venv_tool(tmp_path)
    monkeypatch.setenv("PATH", "/usr/bin:/bin")

    # When `run_subprocess` invokes that binary directly
    result = run_subprocess([str(tool)], tmp_path)

    # Then its `bin` directory is prepended ahead of the existing `PATH`
    assert result.returncode == 0
    assert result.stdout == f"{bin_dir}:/usr/bin:/bin"


def test_non_venv_binary_keeps_existing_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Invoking a command outside a venv does not alter `PATH`."""
    # Given a script in a directory without a parent `pyvenv.cfg`
    monkeypatch.setenv("PATH", "/usr/bin:/bin")

    # When `run_subprocess` runs Python from the current test environment with `-c`
    # only if checked via a standalone `/bin/sh` command
    result = run_subprocess(["/bin/sh", "-c", 'printf "%s" "$PATH"'], tmp_path)

    # Then the subprocess inherits the existing `PATH` unchanged
    assert result.returncode == 0
    assert result.stdout == "/usr/bin:/bin"


def test_venv_bin_already_first_is_not_duplicated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When the venv `bin` directory is already first in `PATH`, it is not repeated."""
    # Given a fake venv whose `bin` directory is already first in `PATH`
    bin_dir, tool = _make_fake_venv_tool(tmp_path)
    existing = f"{bin_dir}:/usr/bin"
    monkeypatch.setenv("PATH", existing)

    # When `run_subprocess` invokes that binary
    result = run_subprocess([str(tool)], tmp_path)

    # Then `PATH` is left without a duplicate leading entry
    assert result.returncode == 0
    assert result.stdout == existing


def test_missing_executable_returns_exit_code_127(tmp_path: Path) -> None:
    """Missing executables return exit code 127 without raising."""
    # Given a path to an executable that does not exist
    missing = tmp_path / f"no-such-binary-{sys.implementation.name}"

    # When `run_subprocess` tries to invoke it
    result = run_subprocess([str(missing)], tmp_path)

    # Then it returns exit code 127 with empty streams
    assert (result.returncode, result.stdout, result.stderr) == (127, "", "")
