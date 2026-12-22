# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.next.retired.RetiredDeliveryChecker`."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from wio.models.commits import Commit
from wio.models.config import Action, Config, Stage, Trailers
from wio.models.frozen import freeze
from wio.models.retired import (
    AwaitingRef,
    NoRecords,
    RefUnavailable,
    Satisfied,
    Unsatisfied,
)
from wio.next.retired import RetiredDeliveryChecker

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path


@dataclass
class _FakeHistory:
    """In-memory `History` tracking `first_parents` and `rev_parse` call counts."""

    by_revision: Mapping[str, Sequence[Commit]] = field(default_factory=dict)
    refs: Mapping[str, str] = field(default_factory=dict)
    first_parent_calls: list[str] = field(default_factory=list)
    rev_parse_calls: list[str] = field(default_factory=list)
    list_files_calls: list[str] = field(default_factory=list)
    show_calls: list[tuple[str, Path]] = field(default_factory=list)

    def rev_parse(self, revision: str) -> str:
        """Resolve a configured ref or raise `ValueError`."""
        self.rev_parse_calls.append(revision)
        if revision not in self.refs:
            msg = f"Unknown revision: {revision}"
            raise ValueError(msg)
        return self.refs[revision]

    def history(self, revision_range: str) -> Sequence[Commit]:
        """Unused range query."""
        raise NotImplementedError(revision_range)

    def first_parents(self, revision: str) -> Sequence[Commit]:
        """Return configured first-parent commits (newest first)."""
        self.first_parent_calls.append(revision)
        if revision not in self.by_revision:
            msg = f"Unknown revision: {revision}"
            raise ValueError(msg)
        return self.by_revision[revision]

    def list_files(self, revision: str) -> Sequence[Path]:
        """Record any forbidden tree listing."""
        self.list_files_calls.append(revision)
        raise NotImplementedError(revision)

    def show(self, revision: str, path: Path) -> str | None:
        """Record any forbidden file read."""
        self.show_calls.append((revision, path))
        msg = f"{revision}:{path}"
        raise NotImplementedError(msg)


def _rec(
    work: str,
    action: str,
    stage: str,
    *,
    pipeline: str | None = None,
    result: str | None = None,
    judge: str | None = None,
) -> str:
    """Build one `Wio-*` record paragraph."""
    lines = [f"Wio-Work: {work}", f"Wio-Action: {action}"]
    if pipeline is not None:
        lines.append(f"Wio-Pipeline: {pipeline}")
    lines.append(f"Wio-Stage: {stage}")
    if result is not None:
        lines.append(f"Wio-Result: {result}")
    if judge is not None:
        lines.append(f"Wio-Judge: {judge}")
    return "\n".join(lines)


def _config(
    *,
    completion_ref: str | None = None,
    invalidated_by: tuple[str, ...] = ("amend",),
) -> Config:
    """Build a test `Config` with agent and human gates."""
    return Config(
        trailers=Trailers(reader="scan"),
        actions=freeze(
            {
                "deliver": Action(
                    "deliver",
                    completion_ref=completion_ref,
                    invalidated_by=invalidated_by,
                ),
                "amend": Action("amend", on_demand=True),
            }
        ),
        stages=freeze(
            {
                "build": Stage(goal="build"),
                "review": Stage(goal="review", gate=True),
                "docs": Stage(goal="docs"),
                "docs-review": Stage(goal="docs-review", gate=True),
                "confirm": Stage(goal="confirm", gate=True, judge="human"),
            }
        ),
    )


def test_adapter_returns_no_records_for_unknown_or_unborn_head() -> None:
    """AC-5: returns `NoRecords` when `HEAD` has no non-reverted records for the id."""
    # Given an empty first-parent history at `HEAD` and a configured `completion_ref`
    history = _FakeHistory(by_revision={"HEAD": []})
    checker = RetiredDeliveryChecker(history)
    config = _config(completion_ref="refs/remotes/origin/main")

    # When `check_action` evaluates an unknown Work id
    outcome = checker.check_action("ghost1", "deliver", config)

    # Then `NoRecords()` is returned without resolving any completion ref
    assert outcome == NoRecords()
    assert history.rev_parse_calls == []


def test_adapter_bypasses_human_gates_without_wio_auto() -> None:
    """AC-5: unconfirmed human gates bypass against the exact recorded pipeline."""
    # Given a recorded pipeline ending in a human gate with no confirm record at `HEAD`
    pipe = "build, review, confirm"
    review = _rec(
        "aaa111", "deliver", "review", pipeline=pipe, result="pass", judge="agent"
    )
    build = _rec("aaa111", "deliver", "build", pipeline=pipe)
    msg = f"feat: deliver\n\n{build}\n\n{review}"
    history = _FakeHistory(by_revision={"HEAD": [Commit("a" * 40, msg)]})
    checker = RetiredDeliveryChecker(history)

    # When `check_action` evaluates the retired Work
    outcome = checker.check_action("aaa111", "deliver", _config())

    # Then `Satisfied()` is returned
    assert outcome == Satisfied()


def test_adapter_blocks_non_pass_human_gate_and_unpassed_agent_gate() -> None:
    """AC-5: non-pass human gate or unpassed agent gate returns `Unsatisfied`."""
    # Given effective records with a failed human gate, and another with no agent pass
    pipe = "build, review, confirm"
    review = _rec(
        "aaa111", "deliver", "review", pipeline=pipe, result="pass", judge="agent"
    )
    confirm = _rec(
        "aaa111", "deliver", "confirm", pipeline=pipe, result="fail", judge="human"
    )
    failed_human = (
        f"feat: deliver\n\n{_rec('aaa111', 'deliver', 'build', pipeline=pipe)}\n\n"
        f"{review}\n\n{confirm}"
    )
    missing_agent = (
        f"feat: deliver\n\n{_rec('bbb222', 'deliver', 'build', pipeline=pipe)}"
    )
    history = _FakeHistory(
        by_revision={
            "HEAD": [Commit("b" * 40, missing_agent), Commit("a" * 40, failed_human)]
        }
    )
    checker = RetiredDeliveryChecker(history)

    # When `check_action` evaluates both retired Works
    out_a = checker.check_action("aaa111", "deliver", _config())
    out_b = checker.check_action("bbb222", "deliver", _config())

    # Then both return `Unsatisfied()`
    assert out_a == Unsatisfied()
    assert out_b == Unsatisfied()


def test_adapter_rejects_zero_record_human_gate_only_pipeline() -> None:
    """AC-5: zero consumed stage records never satisfy a retired dependency."""
    # Given a Work with only an unrelated action record at `HEAD`
    msg = f"docs: other\n\n{_rec('aaa111', 'other', 'build', pipeline='build')}"
    history = _FakeHistory(by_revision={"HEAD": [Commit("a" * 40, msg)]})
    checker_no_ref = RetiredDeliveryChecker(history)
    checker_ref = RetiredDeliveryChecker(history)

    # When `check_action` evaluates with and without `completion_ref`
    out_no_ref = checker_no_ref.check_action("aaa111", "deliver", _config())
    out_ref = checker_ref.check_action(
        "aaa111",
        "deliver",
        _config(completion_ref="refs/remotes/origin/main"),
    )

    # Then neither satisfies the retired dependency
    assert out_no_ref == Unsatisfied()
    assert out_ref == Unsatisfied()


def test_adapter_honors_reverts_and_invalidated_by_cutoffs() -> None:
    """AC-5: reverted delivery commits and `invalidated_by` block satisfaction."""
    # Given a reverted delivery commit for `aaa111` and an amended delivery for `bbb222`
    sha_a = "1" * 40
    deliver_a = Commit(
        sha_a, f"feat: a\n\n{_rec('aaa111', 'deliver', 'build', pipeline='build')}"
    )
    revert_a = Commit("2" * 40, f"Revert\n\nThis reverts commit {sha_a}.")
    deliver_b = Commit(
        "3" * 40, f"feat: b\n\n{_rec('bbb222', 'deliver', 'build', pipeline='build')}"
    )
    amend_b = Commit(
        "4" * 40, f"docs: amend\n\n{_rec('bbb222', 'amend', 'build', pipeline='build')}"
    )
    history = _FakeHistory(
        by_revision={"HEAD": [amend_b, deliver_b, revert_a, deliver_a]}
    )
    checker = RetiredDeliveryChecker(history)

    # When `check_action` evaluates both retired Works
    out_a = checker.check_action("aaa111", "deliver", _config())
    out_b = checker.check_action("bbb222", "deliver", _config())

    # Then reverted `aaa111` has `NoRecords` and invalidated `bbb222` is `Unsatisfied`
    assert out_a == NoRecords()
    assert out_b == Unsatisfied()


def test_adapter_verifies_completion_ref_outcomes() -> None:
    """AC-6: enforces `evaluate_action_completion` parity for recorded pipeline."""
    # Given landed, unlanded, ref-unavailable, and reverted-on-ref histories
    ref = "refs/remotes/origin/main"
    cfg = _config(completion_ref=ref)
    sha = "a" * 40
    deliver = Commit(
        sha, f"feat: a\n\n{_rec('aaa111', 'deliver', 'build', pipeline='build')}"
    )
    revert = Commit("b" * 40, f"Revert\n\nThis reverts commit {sha}.")

    cases = {
        "landed": _FakeHistory(
            by_revision={"HEAD": [deliver], sha: [deliver]}, refs={ref: sha}
        ),
        "unlanded": _FakeHistory(
            by_revision={"HEAD": [deliver], "c" * 40: []}, refs={ref: "c" * 40}
        ),
        "missing": _FakeHistory(by_revision={"HEAD": [deliver]}, refs={}),
        "reverted": _FakeHistory(
            by_revision={"HEAD": [deliver], "b" * 40: [revert, deliver]},
            refs={ref: "b" * 40},
        ),
    }

    # When `check_action` evaluates each scenario
    outcomes = {
        name: RetiredDeliveryChecker(hist).check_action("aaa111", "deliver", cfg)
        for name, hist in cases.items()
    }

    # Then each scenario produces its expected `RetiredOutcome`
    assert outcomes == {
        "landed": Satisfied(),
        "unlanded": AwaitingRef(ref),
        "missing": RefUnavailable(ref),
        "reverted": AwaitingRef(ref),
    }


def test_adapter_rejects_premature_retirement_of_fuller_recorded_pipeline() -> None:
    """AC-5: partial records for a fuller recorded pipeline fail despite config."""
    # Given `aaa111` recorded build + review pass under a 5-stage `Wio-Pipeline`
    full = "build, review, docs, docs-review, confirm"
    review = _rec(
        "aaa111", "deliver", "review", pipeline=full, result="pass", judge="agent"
    )
    msg = (
        f"feat: partial\n\n{_rec('aaa111', 'deliver', 'build', pipeline=full)}\n\n"
        f"{review}"
    )
    history = _FakeHistory(by_revision={"HEAD": [Commit("a" * 40, msg)]})

    # When `check_action` evaluates `aaa111`
    outcome = RetiredDeliveryChecker(history).check_action(
        "aaa111", "deliver", _config()
    )

    # Then it returns `Unsatisfied()` rather than matching a shorter pipeline
    assert outcome == Unsatisfied()


def test_adapter_rejects_missing_removed_stage_and_malformed_pipeline() -> None:
    """AC-5: missing `Wio-Pipeline`, removed config stage, or malformed line fails."""
    # Given records with omitted, unknown-stage, and malformed `Wio-Pipeline`
    omitted = Commit("1" * 40, f"feat: o\n\n{_rec('aaa111', 'deliver', 'build')}")
    removed_rec = _rec("bbb222", "deliver", "build", pipeline="build, retired-stage")
    removed = Commit("2" * 40, f"feat: r\n\n{removed_rec}")
    malformed = Commit(
        "3" * 40,
        f"feat: m\n\n{_rec('ccc333', 'deliver', 'build', pipeline='build,review')}",
    )
    history = _FakeHistory(by_revision={"HEAD": [malformed, removed, omitted]})
    checker = RetiredDeliveryChecker(history)

    # When `check_action` evaluates each retired Work
    out_omitted = checker.check_action("aaa111", "deliver", _config())
    out_removed = checker.check_action("bbb222", "deliver", _config())
    out_malformed = checker.check_action("ccc333", "deliver", _config())

    # Then omitted and removed-stage return `Unsatisfied()` and malformed `NoRecords()`
    assert out_omitted == Unsatisfied()
    assert out_removed == Unsatisfied()
    assert out_malformed == NoRecords()


def test_adapter_returns_unsatisfied_when_malformed_deliver_has_other_action() -> None:
    """AC-5: malformed `deliver` plus another action's record returns `Unsatisfied`."""
    # Given `ddd444` with a valid `amend` record and a malformed `deliver` record
    other = Commit(
        "1" * 40,
        f"docs: amend\n\n{_rec('ddd444', 'amend', 'build', pipeline='build')}",
    )
    malformed = Commit(
        "2" * 40,
        f"feat: bad\n\n{_rec('ddd444', 'deliver', 'build', pipeline='build,review')}",
    )
    history = _FakeHistory(by_revision={"HEAD": [malformed, other]})

    # When `check_action` evaluates `ddd444` for `deliver`
    outcome = RetiredDeliveryChecker(history).check_action(
        "ddd444", "deliver", _config()
    )

    # Then `Unsatisfied()` is returned (not `NoRecords()`)
    assert outcome == Unsatisfied()


def test_adapter_uses_latest_fresh_pipeline_after_invalidation() -> None:
    """AC-5: re-delivery after `invalidated_by` resolves pipeline from fresh run."""
    # Given an older 3-stage delivery, an `amend`, and a fresh 2-stage re-delivery
    old_rec = _rec("aaa111", "deliver", "build", pipeline="build, review, confirm")
    old = Commit("1" * 40, f"feat: old\n\n{old_rec}")
    amend_rec = _rec("aaa111", "amend", "build", pipeline="build")
    amend = Commit("2" * 40, f"docs: amend\n\n{amend_rec}")
    fresh_rec = _rec("aaa111", "deliver", "build", pipeline="build, confirm")
    fresh = Commit("3" * 40, f"feat: fresh\n\n{fresh_rec}")
    history = _FakeHistory(by_revision={"HEAD": [fresh, amend, old]})

    # When `check_action` evaluates `aaa111`
    outcome = RetiredDeliveryChecker(history).check_action(
        "aaa111", "deliver", _config()
    )

    # Then the latest fresh recorded pipeline (`build, confirm`) satisfies `deliver`
    assert outcome == Satisfied()


def test_adapter_caches_head_and_completion_ref_snapshots_per_invocation() -> None:
    """Constraint: zero extra git queries, `list_files`, or `show` calls."""
    # Given multiple `check_action` calls across different retired ids
    ref = "refs/remotes/origin/main"
    cfg = _config(completion_ref=ref)
    sha = "a" * 40
    deliver = Commit(
        sha,
        f"feat: both\n\n{_rec('aaa111', 'deliver', 'build', pipeline='build')}\n\n"
        f"{_rec('bbb222', 'deliver', 'build', pipeline='build')}",
    )
    history = _FakeHistory(
        by_revision={"HEAD": [deliver], sha: [deliver]}, refs={ref: sha}
    )
    checker = RetiredDeliveryChecker(history)

    # When `check_action` runs multiple times on the same checker instance
    out_a = checker.check_action("aaa111", "deliver", cfg)
    out_b = checker.check_action("bbb222", "deliver", cfg)

    # Then `HEAD` and `ref` are queried once each with zero `list_files`/`show`
    assert out_a == Satisfied()
    assert out_b == Satisfied()
    assert history.first_parent_calls.count("HEAD") == 1
    assert history.rev_parse_calls == [ref]
    assert history.list_files_calls == []
    assert history.show_calls == []
