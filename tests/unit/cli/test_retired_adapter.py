# SPDX-License-Identifier: Apache-2.0
"""Unit tests for the CLI adapter wiring `RetiredDeliveryChecker` to `wio.next`."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from wio.cli.table import _RetiredDeliveryChecker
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
        """Unused tree listing."""
        raise NotImplementedError(revision)

    def show(self, revision: str, path: Path) -> str | None:
        """Unused file read."""
        msg = f"{revision}:{path}"
        raise NotImplementedError(msg)


def _rec(
    work: str,
    action: str,
    stage: str,
    *,
    result: str | None = None,
    judge: str | None = None,
) -> str:
    """Build one `Wio-*` record paragraph."""
    lines = [f"Wio-Work: {work}", f"Wio-Action: {action}", f"Wio-Stage: {stage}"]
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
                "confirm": Stage(goal="confirm", gate=True, judge="human"),
            }
        ),
    )


def test_adapter_returns_no_records_for_unknown_or_unborn_head() -> None:
    """AC-4: returns `NoRecords` when `HEAD` has no non-reverted records for the id."""
    # Given an empty first-parent history at `HEAD` and a configured `completion_ref`
    history = _FakeHistory(by_revision={"HEAD": []})
    checker = _RetiredDeliveryChecker(history)
    config = _config(completion_ref="refs/remotes/origin/main")

    # When `check_action` evaluates an unknown Work id
    outcome = checker.check_action("ghost1", "deliver", (("build",),), config)

    # Then `NoRecords()` is returned without resolving any completion ref
    assert outcome == NoRecords()
    assert history.rev_parse_calls == []


def test_adapter_bypasses_human_gates_without_wio_auto() -> None:
    """AC-2: unconfirmed and agent-passed human gates bypass without `WIO_AUTO`."""
    # Given a pipeline ending in a human gate with no confirm record at `HEAD`
    msg = f"feat: deliver\n\n{_rec('aaa111', 'deliver', 'build')}\n\n" + _rec(
        "aaa111", "deliver", "review", result="pass", judge="agent"
    )
    history = _FakeHistory(by_revision={"HEAD": [Commit("a" * 40, msg)]})
    checker = _RetiredDeliveryChecker(history)

    # When `check_action` evaluates the retired Work
    outcome = checker.check_action(
        "aaa111", "deliver", (("build", "review", "confirm"),), _config()
    )

    # Then `Satisfied()` is returned
    assert outcome == Satisfied()


def test_adapter_blocks_non_pass_human_gate_and_unpassed_agent_gate() -> None:
    """AC-2: non-pass human gate or unpassed agent gate returns `Unsatisfied`."""
    # Given effective records with a failed human gate, and another with no agent pass
    failed_human = (
        f"feat: deliver\n\n{_rec('aaa111', 'deliver', 'build')}\n\n"
        f"{_rec('aaa111', 'deliver', 'review', result='pass', judge='agent')}\n\n"
        f"{_rec('aaa111', 'deliver', 'confirm', result='fail', judge='human')}"
    )
    missing_agent = f"feat: deliver\n\n{_rec('bbb222', 'deliver', 'build')}"
    history = _FakeHistory(
        by_revision={
            "HEAD": [Commit("b" * 40, missing_agent), Commit("a" * 40, failed_human)]
        }
    )
    checker = _RetiredDeliveryChecker(history)
    pipelines = (("build", "review", "confirm"),)

    # When `check_action` evaluates both retired Works
    out_a = checker.check_action("aaa111", "deliver", pipelines, _config())
    out_b = checker.check_action("bbb222", "deliver", pipelines, _config())

    # Then both return `Unsatisfied()`
    assert out_a == Unsatisfied()
    assert out_b == Unsatisfied()


def test_adapter_rejects_zero_record_human_gate_only_pipeline() -> None:
    """AC-1/AC-3: zero consumed stage records never satisfy a retired dependency."""
    # Given a human-gate-only pipeline and a Work with only an unrelated record
    msg = f"docs: other\n\n{_rec('aaa111', 'other', 'build')}"
    history = _FakeHistory(by_revision={"HEAD": [Commit("a" * 40, msg)]})
    checker_no_ref = _RetiredDeliveryChecker(history)
    checker_ref = _RetiredDeliveryChecker(history)

    # When `check_action` evaluates with and without `completion_ref`
    out_no_ref = checker_no_ref.check_action(
        "aaa111", "deliver", (("confirm",),), _config()
    )
    out_ref = checker_ref.check_action(
        "aaa111",
        "deliver",
        (("confirm",),),
        _config(completion_ref="refs/remotes/origin/main"),
    )

    # Then neither satisfies the retired dependency
    assert out_no_ref == Unsatisfied()
    assert out_ref == Unsatisfied()


def test_adapter_honors_reverts_and_invalidated_by_cutoffs() -> None:
    """AC-4: reverted delivery commits and `invalidated_by` block satisfaction."""
    # Given a reverted delivery commit for `aaa111` and an amended delivery for `bbb222`
    sha_a = "1" * 40
    deliver_a = Commit(sha_a, f"feat: a\n\n{_rec('aaa111', 'deliver', 'build')}")
    revert_a = Commit("2" * 40, f"Revert\n\nThis reverts commit {sha_a}.")
    deliver_b = Commit("3" * 40, f"feat: b\n\n{_rec('bbb222', 'deliver', 'build')}")
    amend_b = Commit("4" * 40, f"docs: amend\n\n{_rec('bbb222', 'amend', 'build')}")
    history = _FakeHistory(
        by_revision={"HEAD": [amend_b, deliver_b, revert_a, deliver_a]}
    )
    checker = _RetiredDeliveryChecker(history)

    # When `check_action` evaluates both retired Works
    out_a = checker.check_action("aaa111", "deliver", (("build",),), _config())
    out_b = checker.check_action("bbb222", "deliver", (("build",),), _config())

    # Then reverted `aaa111` has `NoRecords` and invalidated `bbb222` is `Unsatisfied`
    assert out_a == NoRecords()
    assert out_b == Unsatisfied()


def test_adapter_verifies_completion_ref_outcomes() -> None:
    """AC-3: enforces `evaluate_action_completion` parity for `completion_ref`."""
    # Given landed, unlanded, ref-unavailable, and reverted-on-ref histories
    ref = "refs/remotes/origin/main"
    cfg = _config(completion_ref=ref)
    sha = "a" * 40
    deliver = Commit(sha, f"feat: a\n\n{_rec('aaa111', 'deliver', 'build')}")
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
        name: _RetiredDeliveryChecker(hist).check_action(
            "aaa111", "deliver", (("build",),), cfg
        )
        for name, hist in cases.items()
    }

    # Then each scenario produces its expected `RetiredOutcome`
    assert outcomes == {
        "landed": Satisfied(),
        "unlanded": AwaitingRef(ref),
        "missing": RefUnavailable(ref),
        "reverted": AwaitingRef(ref),
    }


def test_adapter_caches_head_and_completion_ref_snapshots_per_invocation() -> None:
    """Constraint: resolves `HEAD` and each distinct `completion_ref` at most once."""
    # Given multiple `check_action` calls across different retired ids and pipelines
    ref = "refs/remotes/origin/main"
    cfg = _config(completion_ref=ref)
    sha = "a" * 40
    deliver = Commit(
        sha,
        f"feat: both\n\n{_rec('aaa111', 'deliver', 'build')}\n\n"
        f"{_rec('bbb222', 'deliver', 'build')}",
    )
    history = _FakeHistory(
        by_revision={"HEAD": [deliver], sha: [deliver]}, refs={ref: sha}
    )
    checker = _RetiredDeliveryChecker(history)

    # When `check_action` runs multiple times on the same checker instance
    out_a = checker.check_action(
        "aaa111", "deliver", (("build", "review"), ("build",)), cfg
    )
    out_b = checker.check_action("bbb222", "deliver", (("build",),), cfg)

    # Then `first_parents("HEAD")` and `rev_parse(ref)` are each called exactly once
    assert out_a == Satisfied()
    assert out_b == Satisfied()
    assert history.first_parent_calls.count("HEAD") == 1
    assert history.rev_parse_calls == [ref]
