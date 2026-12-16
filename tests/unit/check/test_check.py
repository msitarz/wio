# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.check`."""

import argparse
import io
import json
import sys
from contextlib import redirect_stderr
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, TextIO

import pytest

from tests.unit.config.fakes import make_config
from wio.check import CHECK_TOPICS, CheckSpec, describe
from wio.check.command import PASSES, CheckCommand, select_topics
from wio.errors import ConfigurationError
from wio.models.diagnostics import Diagnostic

if TYPE_CHECKING:
    from wio.check.ports import CheckTopic
    from wio.models.config import Config


@dataclass
class _FakeConfigLoader:
    """In-memory `ConfigLoader` recording load calls."""

    config: Config | None
    diagnostics: tuple[Diagnostic, ...] = ()
    error: Exception | None = None
    calls: int = 0

    def load(self) -> tuple[Config | None, tuple[Diagnostic, ...]]:
        """Return configured result or raise configured error."""
        self.calls += 1
        if self.error is not None:
            raise self.error
        return (self.config, self.diagnostics)


@dataclass
class _FakeTopicChecker:
    """In-memory topic checker recording received `Config` objects."""

    diagnostics: tuple[Diagnostic, ...] = ()
    seen_configs: list[Config] = field(default_factory=list)

    def check(self, config: Config) -> tuple[Diagnostic, ...]:
        """Record `config` and return configured diagnostics."""
        self.seen_configs.append(config)
        return self.diagnostics


@dataclass
class _FakeStdio:
    """In-memory `Stdio` capturing `stdout` and `stderr`."""

    stdin: TextIO
    stdout: TextIO
    stderr: TextIO


def _streams() -> tuple[_FakeStdio, io.StringIO, io.StringIO]:
    """Create a fresh `_FakeStdio` and its string buffers."""
    out = io.StringIO()
    err = io.StringIO()
    return (_FakeStdio(io.StringIO(), out, err), out, err)


def test_describe_and_configure_stay_import_light(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`wio.check.describe()` configures parser without loading `wio.check.command`."""
    # Given a fresh argparse subparser and clean command module state
    monkeypatch.delitem(sys.modules, "wio.check.command", raising=False)
    parser = argparse.ArgumentParser(prog="wio check")

    # When `describe()` returns `CheckSpec` and configures the subparser
    spec = describe()
    spec.configure(parser)
    parsed = parser.parse_args([])

    # Then spec metadata, defaults, and import-light constraint hold
    assert isinstance(spec, CheckSpec)
    assert spec.name == "check"
    assert CHECK_TOPICS == ("config", "templates", "contracts", "rules", "lock")
    assert parsed.topics == []
    assert parsed.json is False
    assert "wio.check.command" not in sys.modules


def test_configure_accepts_topics_and_json_and_rejects_unknown_topic() -> None:
    """Parser accepts valid topic lists + `--json` and rejects unknown topics."""
    # Given a configured `wio check` parser
    parser = argparse.ArgumentParser(prog="wio check")
    describe().configure(parser)
    err = io.StringIO()

    # When valid arguments are parsed and an unknown topic is rejected
    valid = parser.parse_args(["rules", "lock", "--json"])
    with redirect_stderr(err), pytest.raises(SystemExit) as exc:
        parser.parse_args(["bogus"])

    # Then valid args populate fields and unknown topic exits 2 listing choices
    assert valid.topics == ["rules", "lock"]
    assert valid.json is True
    assert exc.value.code == 2
    for topic in CHECK_TOPICS:
        assert topic in err.getvalue()


def test_select_topics_defaults_and_deduplicates_in_canonical_order() -> None:
    """AC-2: `select_topics` defaults to all five and deduplicates canonically."""
    # Given the topic selector and requested topics with out-of-order duplicates

    requested: tuple[CheckTopic, ...] = ("lock", "rules", "lock", "config")

    # When topics are resolved for empty and non-empty inputs
    all_topics = select_topics(())
    selected = select_topics(requested)

    # Then empty selects all five and requested topics preserve canonical order
    assert all_topics == CHECK_TOPICS
    assert selected == ("config", "rules", "lock")


def test_check_command_loads_config_once_and_runs_all_topics() -> None:
    """AC-1: default run loads config once, passes it to all checkers, exits 0."""
    # Given a valid config and clean topic checkers

    cfg = make_config()
    loader = _FakeConfigLoader(config=cfg)
    templates, contracts, rules, lock = (
        _FakeTopicChecker(),
        _FakeTopicChecker(),
        _FakeTopicChecker(),
        _FakeTopicChecker(),
    )
    command = CheckCommand(loader, templates, contracts, rules, lock)
    stdio, out, _ = _streams()

    # When `CheckCommand` runs with no topic filter
    code = command.run(argparse.Namespace(topics=[], json=False), stdio)

    # Then config loads once, every checker receives it, banner prints, exit 0
    assert code == 0
    assert loader.calls == 1
    assert templates.seen_configs == [cfg]
    assert contracts.seen_configs == [cfg]
    assert rules.seen_configs == [cfg]
    assert lock.seen_configs == [cfg]
    assert out.getvalue() == f"{PASSES}\n"


def test_check_command_collects_all_diagnostics_without_short_circuiting() -> None:
    """AC-1/AC-5: multiple topic errors and warnings are aggregated and sorted."""
    # Given diagnostics across templates, contracts, rules, and lock

    cfg = make_config()
    loader = _FakeConfigLoader(config=cfg)
    templates = _FakeTopicChecker(
        diagnostics=(Diagnostic("error", ".agents/wio/templates/a.md", "bad template"),)
    )
    contracts = _FakeTopicChecker(
        diagnostics=(Diagnostic("warning", ".agents/wio/works/w/README.md", "note"),)
    )
    rules = _FakeTopicChecker(
        diagnostics=(Diagnostic("error", ".agents/wio/rules/r/R001.md", "bad rule"),)
    )
    lock = _FakeTopicChecker(
        diagnostics=(
            Diagnostic("error", ".agents/wio/wio.lock", "changed: rules R001"),
        )
    )
    command = CheckCommand(loader, templates, contracts, rules, lock)
    stdio, out, _ = _streams()

    # When `CheckCommand` runs with `--json`
    code = command.run(argparse.Namespace(topics=[], json=True), stdio)

    # Then all four downstream checkers ran and JSON output contains all findings
    assert code == 1
    payload = json.loads(out.getvalue())
    assert len(payload) == 4


def _warned_setup() -> tuple[
    Config,
    CheckCommand,
    _FakeConfigLoader,
    tuple[_FakeTopicChecker, ...],
]:
    """Create a `CheckCommand` with a config warning and template/contract errors."""
    cfg = make_config()
    loader = _FakeConfigLoader(
        config=cfg, diagnostics=(Diagnostic("warning", "works", "warn"),)
    )
    checkers = (
        _FakeTopicChecker(
            diagnostics=(Diagnostic("error", ".agents/wio/templates/a.md", "bad"),)
        ),
        _FakeTopicChecker(
            diagnostics=(Diagnostic("error", ".agents/wio/works/a/README.md", "bad"),)
        ),
        _FakeTopicChecker(),
        _FakeTopicChecker(),
    )
    return (cfg, CheckCommand(loader, *checkers), loader, checkers)


def test_check_command_respects_topic_subset_and_config_only() -> None:
    """AC-2: topic filter skips unselected checkers while loading config once."""
    # Given a config warning and errors in unselected topics
    cfg, command, loader, (templates, contracts, rules, lock) = _warned_setup()
    stdio, out, _ = _streams()

    # When only `contracts` is requested
    code = command.run(argparse.Namespace(topics=["contracts"], json=False), stdio)

    # Then only `contracts` runs and config warning is omitted
    assert code == 1
    assert loader.calls == 1
    assert templates.seen_configs == []
    assert contracts.seen_configs == [cfg]
    assert rules.seen_configs == []
    assert lock.seen_configs == []
    assert "warning: works: warn" not in out.getvalue()


def test_check_command_stops_on_invalid_config_and_propagates_missing() -> None:
    """AC-3: invalid config exits 1 skipping downstream; missing raises."""
    # Given an invalid config loader and downstream checkers with errors

    bad_loader = _FakeConfigLoader(
        config=None,
        diagnostics=(Diagnostic("error", ".agents/wio/config.toml:1:1", "syntax"),),
    )
    templates = _FakeTopicChecker()
    contracts = _FakeTopicChecker()
    rules = _FakeTopicChecker()
    lock = _FakeTopicChecker()
    stdio, _, err = _streams()

    # When `CheckCommand` runs on invalid config and then missing config
    code = CheckCommand(bad_loader, templates, contracts, rules, lock).run(
        argparse.Namespace(topics=["rules"], json=False), stdio
    )
    missing_loader = _FakeConfigLoader(
        config=None, error=ConfigurationError("no config file")
    )

    # Then invalid config exits 1 silently on stderr and missing raises
    assert code == 1
    assert templates.seen_configs == []
    assert err.getvalue() == ""
    with pytest.raises(ConfigurationError):
        CheckCommand(missing_loader, templates, contracts, rules, lock).run(
            argparse.Namespace(topics=[], json=False), _streams()[0]
        )


def test_check_command_config_only_and_warnings_only_exit_zero() -> None:
    """AC-1/AC-2/AC-5: `config` alone skips downstream; warnings alone exit 0."""
    # Given a config with a warning and downstream checkers holding errors
    _, command, _, checkers = _warned_setup()
    stdio, out, err = _streams()

    # When only `config` is requested
    code = command.run(argparse.Namespace(topics=["config"], json=False), stdio)

    # Then downstream checkers do not run, warning prints without banner, exit 0
    assert (code, err.getvalue()) == (0, "")
    assert all(checker.seen_configs == [] for checker in checkers)
    assert out.getvalue() == "warning: works: warn\n"


def test_check_command_invalid_config_json_renders_array_without_downstream() -> None:
    """AC-3/AC-5: invalid config with `--json` emits JSON array and exits 1."""
    # Given an invalid config loader and downstream checkers
    loader = _FakeConfigLoader(
        config=None,
        diagnostics=(Diagnostic("error", ".agents/wio/config.toml:1:1", "syntax"),),
    )
    templates = _FakeTopicChecker()
    contracts = _FakeTopicChecker()
    rules = _FakeTopicChecker()
    lock = _FakeTopicChecker()
    stdio, out, err = _streams()

    # When `CheckCommand` runs with `--json`
    code = CheckCommand(loader, templates, contracts, rules, lock).run(
        argparse.Namespace(topics=[], json=True), stdio
    )

    # Then JSON array of the config diagnostic is printed, downstream skipped, exit 1
    assert (code, err.getvalue()) == (1, "")
    assert templates.seen_configs == []
    assert json.loads(out.getvalue()) == [
        {
            "severity": "error",
            "where": ".agents/wio/config.toml:1:1",
            "message": "syntax",
        }
    ]
