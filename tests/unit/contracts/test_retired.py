# SPDX-License-Identifier: Apache-2.0
"""Unit tests for retired-dependency verification in `wio.contracts`."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from tests.unit.fakes import ROOT, MemoryFileSystem
from wio.contracts.actions import ResolvedAction
from wio.contracts.checking import check_works
from wio.contracts.retired import (
    candidate_pipelines,
    required_dependency_actions,
    retired_dependency_diagnostic,
)
from wio.models.config import Action, Config, Defaults, Stage, Works
from wio.models.diagnostics import Diagnostic
from wio.models.frozen import freeze
from wio.models.retired import (
    AwaitingRef,
    NoRecords,
    RefUnavailable,
    RetiredOutcome,
    Satisfied,
    Unsatisfied,
)
from wio.models.template import Template

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

BASE = ".agents/wio/works"


@dataclass
class _Catalog:
    """Fake `TemplateCatalog` exposing valid and rejected templates."""

    names: tuple[str, ...] = ()
    rejected: tuple[str, ...] = ()

    def find(self, name: str) -> Template | None:
        """Return a `Template` for a known name, or `None`."""
        if name not in self.names:
            return None
        return Template(
            name, "feature", None, None, Path(f"templates/{name}.md"), entry=False
        )

    def is_rejected(self, name: str) -> bool:
        """Report whether `name` is in `rejected`."""
        return name in self.rejected

    def valid_templates(self) -> tuple[Template, ...]:
        """Return all non-rejected templates in order."""
        return tuple(
            Template(
                name, "feature", None, None, Path(f"templates/{name}.md"), entry=False
            )
            for name in self.names
            if name not in self.rejected
        )


@dataclass
class _FakeRetiredChecker:
    """Fake `RetiredDeliveryChecker` returning configured outcomes."""

    outcomes: Mapping[tuple[str, str], RetiredOutcome] = field(default_factory=dict)
    calls: list[tuple[str, str, tuple[tuple[str, ...], ...]]] = field(
        default_factory=list
    )

    def check_action(
        self,
        work_id: str,
        action: str,
        pipelines: Sequence[tuple[str, ...]],
        config: Config,  # noqa: ARG002
    ) -> RetiredOutcome:
        """Record the call and return the configured outcome or `NoRecords()`."""
        self.calls.append((work_id, action, tuple(pipelines)))
        return self.outcomes.get((work_id, action), NoRecords())


def _work_doc(work_id: str, extra: str = "") -> str:
    """Build a minimal valid Work contract markdown document."""
    return f'<!-- wio\nid = "{work_id}"\n{extra}-->\n\n# Title\n'


def _config_with_actions(
    actions: Mapping[str, Action],
    defaults: Mapping[str, str | tuple[str, ...]] | None = None,
    presets: Mapping[str, tuple[str, ...]] | None = None,
) -> Config:
    """Build a `Config` with the given actions, defaults, and stage presets."""
    stage_names = {"s1", "s2", "s3"}
    return Config(
        works=Works(defaults=Defaults(actions=freeze(defaults or {}))),
        actions=freeze(actions),
        stages=freeze({name: Stage(goal=name) for name in stage_names}),
        stage_presets=freeze(presets or {}),
    )


def test_required_dependency_actions_derives_custom_actions() -> None:
    """AC-1: derives distinct `@dependencies:<action>` names from resolved actions."""
    # Given resolved actions with custom `@dependencies:` refs in `after`
    config = _config_with_actions(
        {
            "design": Action("design", after=("@dependencies:spec",)),
            "ship": Action(
                "ship", after=("design", "@dependencies:spec", "@dependencies:ship")
            ),
        }
    )
    resolved = (
        ResolvedAction("design", ("s1",), "defaults", removed=False),
        ResolvedAction("ship", ("s2",), "defaults", removed=False),
    )

    # When required dependency actions are derived
    found = required_dependency_actions(resolved, config)

    # Then distinct dependency action names are returned in first-seen order
    assert found == ("spec", "ship")


def test_required_dependency_actions_ignores_removed_and_same_work_refs() -> None:
    """AC-1: skips removed actions, same-work refs, and `@descendants:` refs."""
    # Given resolved actions with removed entries, plain refs, and `@descendants:` refs
    config = _config_with_actions(
        {
            "removed_act": Action("removed", after=("@dependencies:old",)),
            "ship": Action(
                "ship", after=("define", "@descendants:ship", "@dependencies:ship")
            ),
        }
    )
    resolved = (
        ResolvedAction("removed_act", (), "work", removed=True),
        ResolvedAction("undeclared", ("s1",), "work", removed=False),
        ResolvedAction("ship", ("s2",), "defaults", removed=False),
    )

    # When required dependency actions are derived
    found = required_dependency_actions(resolved, config)

    # Then only non-removed `@dependencies:<action>` targets are returned
    assert found == ("ship",)


def test_candidate_pipelines_gathers_valid_templates_and_defaults() -> None:
    """AC-1: collects distinct resolved stage tuples from templates and defaults."""
    # Given valid template action maps and `[works.defaults.actions]` with presets
    config = _config_with_actions(
        {"ship": Action("ship")},
        defaults={"ship": ("s1", "s3")},
        presets={"leaf": ("s1", "s2")},
    )
    templates = (
        None,
        {"ship": "leaf"},
        {"ship": ("s1", "s2")},
        {"ship": ()},
        {"ship": "unknown_preset"},
    )

    # When candidate pipelines are collected for a required action
    found = candidate_pipelines("ship", config, templates)

    # Then distinct non-empty stage tuples are returned in first-seen order
    assert found == (("s1", "s2"), ("s1", "s3"))


def test_retired_dependency_diagnostic_maps_every_outcome_variant() -> None:
    """AC-3/AC-4: maps `RetiredOutcome` variants to `None` or actionable errors."""
    # Given each `RetiredOutcome` variant
    path = Path(f"{BASE}/b/README.md")
    outcomes: list[RetiredOutcome] = [
        Satisfied(),
        NoRecords(),
        Unsatisfied(),
        AwaitingRef("refs/remotes/origin/main"),
        RefUnavailable("refs/remotes/origin/main"),
    ]

    # When diagnostics are formatted for a dependent Work
    rendered = [
        retired_dependency_diagnostic(path, "aaa111", "deliver", outcome)
        for outcome in outcomes
    ]

    # Then `Satisfied` returns `None` and each failure returns the expected error
    assert rendered[0] is None
    assert rendered[1] == Diagnostic(
        "error", path.as_posix(), "The dependency `aaa111` is not a Work"
    )
    assert rendered[2] is not None
    assert "aaa111" in rendered[2].message
    assert "deliver" in rendered[2].message
    assert "remove `aaa111` from `depends_on`" in rendered[2].message
    assert rendered[3] is not None
    assert "aaa111" in rendered[3].message
    assert "deliver" in rendered[3].message
    assert "refs/remotes/origin/main" in rendered[3].message
    assert rendered[4] is not None
    assert "aaa111" in rendered[4].message
    assert "deliver" in rendered[4].message
    assert "refs/remotes/origin/main" in rendered[4].message


def test_check_works_passes_for_satisfied_retired_dependency() -> None:
    """AC-1: absent `depends_on` id passes when every required action is satisfied."""
    # Given an active Work depending on a retired id and a checker returning `Satisfied`
    config = _config_with_actions(
        {"ship": Action("ship", after=("@dependencies:ship",))},
        defaults={"ship": ("s1",)},
    )
    files = MemoryFileSystem(
        {
            ROOT / BASE / "b/README.md": _work_doc(
                "bbb222", 'depends_on = ["aaa111"]\n'
            ),
            ROOT / "templates/leaf.md": (
                '<!-- wio\nkind = "feature"\n[actions]\nship = ["s1", "s2"]\n-->\n'
            ),
        }
    )
    checker = _FakeRetiredChecker({("aaa111", "ship"): Satisfied()})

    # When `check_works` validates the Works
    found = check_works(ROOT, config, files, _Catalog(names=("leaf",)), retired=checker)

    # Then no diagnostic is reported and candidate pipelines include template + defaults
    assert found == ()
    assert checker.calls == [("aaa111", "ship", (("s1", "s2"), ("s1",)))]


def test_check_works_reports_not_a_work_without_dependencies_after() -> None:
    """AC-1: absent `depends_on` id fails when no `@dependencies:` ref exists."""
    # Given an active Work with no `@dependencies:<action>` in its resolved actions
    config = _config_with_actions({"ship": Action("ship")}, defaults={"ship": ("s1",)})
    files = MemoryFileSystem(
        {ROOT / BASE / "b/README.md": _work_doc("bbb222", 'depends_on = ["aaa111"]\n')}
    )
    checker = _FakeRetiredChecker({("aaa111", "ship"): Satisfied()})

    # When `check_works` validates an absent `depends_on` id
    found = check_works(ROOT, config, files, _Catalog(), retired=checker)

    # Then it reports `The dependency `aaa111` is not a Work` without querying history
    assert found == (
        Diagnostic(
            "error", f"{BASE}/b/README.md", "The dependency `aaa111` is not a Work"
        ),
    )
    assert checker.calls == []


def _two_action_config() -> Config:
    """Build a `Config` requiring `@dependencies:design` and `@dependencies:ship`."""
    return _config_with_actions(
        {
            "design": Action("design", after=("@dependencies:design",)),
            "ship": Action("ship", after=("@dependencies:ship",)),
        },
        defaults={"design": ("s1",), "ship": ("s2",)},
    )


def test_check_works_reports_multiple_required_actions_when_one_fails() -> None:
    """AC-1: fails when a retired dependency satisfies one action but not another."""
    # Given a dependent requiring `design` and `ship`, where `ship` is unsatisfied
    config = _two_action_config()
    files = MemoryFileSystem(
        {ROOT / BASE / "b/README.md": _work_doc("bbb222", 'depends_on = ["aaa111"]\n')}
    )
    checker = _FakeRetiredChecker(
        {("aaa111", "design"): Satisfied(), ("aaa111", "ship"): Unsatisfied()}
    )

    # When `check_works` validates the Works
    found = check_works(ROOT, config, files, _Catalog(), retired=checker)

    # Then an error diagnostic is emitted for the unsatisfied `ship` action only
    assert len(found) == 1
    assert found[0].severity == "error"
    assert found[0].where == f"{BASE}/b/README.md"
    assert "`ship`" in found[0].message


def test_check_works_emits_single_not_a_work_on_no_records_across_actions() -> None:
    """AC-4: emits `not a Work` once across multiple required dependency actions."""
    # Given a dependent requiring `design` and `ship` on an id with no records
    config = _two_action_config()
    files = MemoryFileSystem(
        {ROOT / BASE / "b/README.md": _work_doc("bbb222", 'depends_on = ["ghost1"]\n')}
    )
    checker = _FakeRetiredChecker()

    # When `check_works` validates the Works
    found = check_works(ROOT, config, files, _Catalog(), retired=checker)

    # Then it emits one `not a Work` error and stops checking further actions
    assert found == (
        Diagnostic(
            "error", f"{BASE}/b/README.md", "The dependency `ghost1` is not a Work"
        ),
    )
    assert len(checker.calls) == 1


def test_check_works_preserves_active_dependencies_and_cycles() -> None:
    """AC-1: active dependencies and cycles behave identically to existing check."""
    # Given active Works forming a dependency cycle
    config = _config_with_actions(
        {"deliver": Action("deliver", after=("@dependencies:deliver",))},
        defaults={"deliver": ("s1",)},
    )
    files = MemoryFileSystem(
        {
            ROOT / BASE / "a/README.md": _work_doc(
                "aaa111", 'depends_on = ["bbb222"]\n'
            ),
            ROOT / BASE / "b/README.md": _work_doc(
                "bbb222", 'depends_on = ["aaa111"]\n'
            ),
        }
    )
    checker = _FakeRetiredChecker()

    # When `check_works` validates the Works
    found = check_works(ROOT, config, files, _Catalog(), retired=checker)

    # Then active-graph cycle diagnostics are unchanged and history is not queried
    assert len(found) == 1
    assert found[0].message.startswith("Dependency cycle: ")
    assert checker.calls == []
