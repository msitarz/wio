# SPDX-License-Identifier: Apache-2.0
"""Tests of `Config` and of the `frozendict` helper of `wio.models`."""

import dataclasses
import inspect
from dataclasses import FrozenInstanceError
from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest

from wio.models import config as module
from wio.models.config import (
    DEFAULT_HARNESSES,
    Bundle,
    BundleHarness,
    Config,
    Harness,
    Log,
    Stage,
    StageHarness,
)
from wio.models.frozen import freeze

if TYPE_CHECKING:
    from collections.abc import MutableMapping

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "src"


def test_a_config_with_no_arguments_holds_the_defaults() -> None:
    """A `Config()` is the settings of an empty config file (AC-1)."""
    # Given a config with no setting changed.
    config = Config()

    # When its fields are read.
    tables = [
        config.actions,
        config.roots,
        config.stages,
        config.stage_presets,
        config.rule_presets,
        config.rulesets,
        config.works.defaults.actions,
        config.templates.kinds,
        config.bundle.harnesses,
    ]

    # Then the defaults of AC-1 hold and every open table is empty.
    assert config.gates.results == ("pass", "fail", "unknown")
    assert config.works.hierarchy == "flat"
    assert config.works.dir == ".agents/wio/works"
    assert config.templates.dir == ".agents/wio/templates"
    assert config.trailers.reader == "scan"
    assert config.bundle.separator == "\n\n"
    assert config.bundle.size_threshold is None
    assert config.skills.paths == ()
    assert config.rules_always_include == config.rules_always_exclude == ()
    assert all(len(table) == 0 for table in tables)


def test_the_gates_hold_only_the_results_vocabulary() -> None:
    """`Gates` declares only `results`, and `results` is no field of `Config` (AC-1)."""
    # Given an empty Config
    config = Config()

    # When the fields of the Config and of its gates are listed
    fields = [f.name for f in dataclasses.fields(config.gates)]

    # Then `results` is not a field of the Config, and `Gates` declares only it
    assert "results" not in {f.name for f in dataclasses.fields(config)}
    assert fields == ["results"]


def test_a_config_is_immutable_and_hashable() -> None:
    """A config cannot change and equal configs hash equal (AC-1)."""
    # Given a Config with one stage, an equal one, and a field name
    config = Config(stages=freeze({"build": Stage(goal="Build it.")}))
    equal = Config(stages=freeze({"build": Stage(goal="Build it.")}))
    name = "gates"
    table = cast("MutableMapping[str, Stage]", config.stages)

    # When a field is assigned, or a stage is added to `stages`
    with pytest.raises(FrozenInstanceError):
        setattr(config, name, ())
    with pytest.raises(TypeError):
        table["other"] = Stage()

    # Then each raises, and the hash equals that of an equal config
    assert hash(config) == hash(equal)
    assert config == equal


def test_config_exposes_typed_log_settings() -> None:
    """The config gives consumers immutable harness and log settings."""
    # Given top-level harness settings and event-log env var settings
    harness = Harness(session=("SESSION_ID",))
    log_settings = Log(record_env_vars=("EXTRA_ID",))
    config = Config(harnesses=freeze({"example": harness}), log=log_settings)

    # When a consumer reads top-level harnesses, prefer_harness, and log settings
    log = config.log
    example = config.harnesses["example"]

    # Then the config preserves them and Log omits harness fields
    assert log is log_settings
    assert example == Harness(session=("SESSION_ID",), parent=())
    assert config.prefer_harness == ()
    assert tuple(DEFAULT_HARNESSES) == ("antigravity", "claude-code", "codex")
    assert Config().harnesses == DEFAULT_HARNESSES
    assert log.record_env_vars == ("EXTRA_ID",)
    assert Log().record_env_vars == ("AI_AGENT",)
    assert not hasattr(log, "harnesses")
    assert not hasattr(log, "prefer_harness")


def test_config_exposes_typed_bundle_harness_thresholds() -> None:
    """AC-1: `BundleHarness` and `Bundle.harnesses` hold immutable overrides."""
    # Given per-harness bundle overrides including zero, negative, and omitted values
    bundle = Bundle(
        size_threshold=4096,
        harnesses=freeze(
            {
                "antigravity": BundleHarness(size_threshold=8192),
                "codex": BundleHarness(size_threshold=0),
                "claude-code": BundleHarness(size_threshold=-1),
                "custom": BundleHarness(),
            }
        ),
    )
    config = Config(bundle=bundle)
    equal = Config(bundle=bundle)
    table = cast("MutableMapping[str, BundleHarness]", config.bundle.harnesses)

    # When the per-harness thresholds are read and mutation is attempted
    thresholds = {
        name: entry.size_threshold for name, entry in config.bundle.harnesses.items()
    }
    with pytest.raises(TypeError):
        table["other"] = BundleHarness(size_threshold=1024)

    # Then exact integers and None are preserved and the config hashes equal
    assert thresholds == {
        "antigravity": 8192,
        "codex": 0,
        "claude-code": -1,
        "custom": None,
    }
    assert hash(config) == hash(equal)


def test_every_setting_has_a_description() -> None:
    """Each field of each type reachable from `Config` is described (AC-2)."""
    # Given every dataclass of the module
    classes = [
        c
        for _, c in inspect.getmembers(module, inspect.isclass)
        if dataclasses.is_dataclass(c) and c.__module__ == module.__name__
    ]

    # When their fields are listed
    undescribed = [
        f"{c.__name__}.{f.name}"
        for c in classes
        for f in dataclasses.fields(c)
        if not f.metadata.get("description")
    ]

    # Then each has a non-empty description in its metadata
    assert len(classes) == 17
    assert undescribed == []


def test_config_exposes_typed_stage_harness_overrides() -> None:
    """AC-1: `StageHarness` and `Stage.harnesses` hold immutable overrides."""
    # Given stage defaults and per-harness overrides for session and next_metadata
    stage = Stage(
        goal="Review docs.",
        session="fresh",
        next_metadata="model=flash; read-only",
        harnesses=freeze(
            {
                "codex": StageHarness(
                    session="any", next_metadata="model=luna; effort=low"
                ),
                "claude-code": StageHarness(next_metadata=""),
            }
        ),
    )
    config = Config(stages=freeze({"docs-review": stage}))
    equal = Config(stages=freeze({"docs-review": stage}))
    table = cast("MutableMapping[str, StageHarness]", stage.harnesses)

    # When overrides are inspected and mutation is attempted
    with pytest.raises(TypeError):
        table["other"] = StageHarness(session="fresh")

    # Then defaults, overrides, and hashability hold, and continuable is absent
    assert not hasattr(stage, "continuable")
    assert stage.next_metadata == "model=flash; read-only"
    assert stage.harnesses["codex"] == StageHarness(
        session="any", next_metadata="model=luna; effort=low"
    )
    assert stage.harnesses["claude-code"] == StageHarness(
        session=None, next_metadata=""
    )
    assert hash(config) == hash(equal)
