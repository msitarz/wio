# SPDX-License-Identifier: Apache-2.0
"""Integration tests for `wio.cli` wiring of `wio check`."""

import json
from typing import TYPE_CHECKING

from tests.support import enter, git
from wio.check import CheckCommand
from wio.cli import main, table
from wio.cli.table import COMMANDS, _check
from wio.io.adapters import SystemStdio

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

    from tests.sandbox import Sandbox
    from wio.config.loader import Loaded
    from wio.io.ports import FileSystem, Repository

_PROJECT = {
    ".agents/wio/config.toml": """\
[works.defaults.actions]
deliver = ["implement"]
[actions.deliver]
description = "Deliver"
[roots.docs]
paths = ["."]
rule_presets = ["demo.all"]
[rulesets.demo]
[stages.implement]
goal = "Implement."
""",
    ".agents/wio/works/demo/README.md": """\
<!-- wio
id = "k3m9xq"
roots = ["docs"]
-->

# Demo
""",
    ".agents/wio/rules/demo/ruleset.toml": '[families]\nDOC = "Docs"\n',
    ".agents/wio/rules/demo/DOC001-keep-clear.md": """\
<!-- wio
code = "DOC001"
name = "keep-clear"
-->

Keep docs clear.
""",
}


def _write_project(root: Path) -> None:
    """Populate `root` with a minimal valid wio project."""
    for rel, contents in _PROJECT.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")


def test_check_entry_wires_command_with_real_adapters() -> None:
    """`COMMANDS` entry for `check` wires `CheckCommand` with all five adapters."""
    # Given the `check` entry in `COMMANDS`
    (entry,) = (item for item in COMMANDS if item.package == "check")

    # When `entry.wire()` and `_check()` build the command
    command = entry.wire()

    # Then it is a `CheckCommand` wired to the five component adapters
    assert isinstance(command, CheckCommand)
    assert type(command.config_loader).__name__ == "_CheckConfigLoader"
    assert type(command.templates).__name__ == "_CheckTemplatesChecker"
    assert type(command.contracts).__name__ == "_CheckContractsChecker"
    assert type(command.rules).__name__ == "_CheckRulesChecker"
    assert type(command.lock).__name__ == "_CheckLockChecker"
    loader_fields = vars(command.config_loader)
    assert type(loader_fields["repository"]).__name__ == "GitRepository"
    assert type(loader_fields["files"]).__name__ == "LocalFileSystem"
    assert callable(_check)


def test_check_wiring_loads_config_once_and_runs_all_topics(
    sandbox: Sandbox,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Wired `wio check` loads config once and executes all topic adapters."""
    # Given a valid git repository with config, Work, and rule, and a load spy
    _write_project(sandbox.root)
    git(sandbox, "init", "-q", check=True)
    enter(sandbox, monkeypatch)

    original_load = table.load_config
    loads = 0

    def counting_load(repository: Repository, files: FileSystem) -> Loaded:
        nonlocal loads
        loads += 1
        return original_load(repository, files)

    monkeypatch.setattr(table, "load_config", counting_load)

    # When `wio check` runs in text and JSON topic-subset modes
    text_code = main(["check"], SystemStdio())
    text_out, text_err = capsys.readouterr()
    json_code = main(["check", "rules", "lock", "--json"], SystemStdio())
    json_out, json_err = capsys.readouterr()

    # Then each run loads config once and returns clean check output
    assert (text_code, text_out, text_err) == (0, "All checks pass.\n", "")
    assert (json_code, json.loads(json_out), json_err) == (0, [], "")
    assert loads == 2


def test_check_wiring_stops_on_invalid_config_with_exit_1(
    sandbox: Sandbox,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Wired `wio check` exits 1 with config diagnostics on invalid TOML."""
    # Given a git repository whose `.agents/wio/config.toml` has a syntax error
    _write_project(sandbox.root)
    (sandbox.root / ".agents/wio/config.toml").write_text("bad = [toml\n", "utf-8")
    git(sandbox, "init", "-q", check=True)
    enter(sandbox, monkeypatch)

    # When `wio check` runs
    code = main(["check"], SystemStdio())
    out, err = capsys.readouterr()

    # Then config diagnostics go to stdout, stderr is empty, and exit code is 1
    assert code == 1
    assert err == ""
    assert ".agents/wio/config.toml:" in out
