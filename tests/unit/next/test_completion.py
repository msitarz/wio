# SPDX-License-Identifier: Apache-2.0
"""Acceptance scenarios for verifying action completion on a git ref."""

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pytest

from wio.config.listing import as_object, settings_of
from wio.config.loader import load_config
from wio.formats.git_ref import is_valid_completion_ref
from wio.io.adapters import LocalFileSystem
from wio.models.commits import Commit
from wio.models.config import Action, Config, Stage
from wio.next.completion import RevisionSnapshots, evaluate_action_completion
from wio.next.state import WorkSummary

if TYPE_CHECKING:
    from pathlib import Path


@dataclass
class _FakeRepo:
    """Minimal `Repository` double rooted at one temporary directory."""

    path: Path

    def root(self) -> Path:
        """Return the repository root."""
        return self.path

    def identity(self) -> Path:
        """Return the clone identity."""
        return self.path

    def show_index(self, path: Path) -> str | None:
        """Return `None` for all staged files."""
        del path
        return None

    def is_dirty(self) -> bool:
        """Return `False`."""
        return False


@dataclass
class _FakeHistory:
    """In-memory `History` double mapping refs to commits and first-parent logs."""

    refs: dict[str, str] = field(default_factory=dict)
    logs: dict[str, tuple[Commit, ...]] = field(default_factory=dict)
    rev_parse_calls: list[str] = field(default_factory=list)
    first_parents_calls: list[str] = field(default_factory=list)

    def rev_parse(self, revision: str) -> str:
        """Resolve `revision` from `self.refs`, or raise `ValueError`."""
        self.rev_parse_calls.append(revision)
        if revision not in self.refs:
            msg = f"unknown revision: {revision}"
            raise ValueError(msg)
        return self.refs[revision]

    def history(self, revision_range: str) -> tuple[Commit, ...]:
        """Unused in completion verification tests."""
        del revision_range
        return ()

    def first_parents(self, revision: str) -> tuple[Commit, ...]:
        """Return newest-first commits for `revision`, or raise `ValueError`."""
        self.first_parents_calls.append(revision)
        if revision not in self.logs:
            msg = f"unknown revision: {revision}"
            raise ValueError(msg)
        return self.logs[revision]

    def list_files(self, revision: str) -> tuple[Path, ...]:
        """Unused in completion verification tests."""
        del revision
        return ()

    def show(self, revision: str, path: Path) -> str | None:
        """Unused in completion verification tests."""
        del revision, path
        return None


def _commit(sha: str, *blocks: str) -> Commit:
    """Build a commit whose message joins `blocks` with blank lines."""
    body = "\n\n".join(blocks)
    return Commit(id=sha, message=f"chore: {sha[:7]}\n\n{body}\n")


def _record(
    work: str,
    action: str,
    stage: str,
    *,
    result: str | None = None,
    judge: str | None = None,
) -> str:
    """Format one `Wio-*` trailer block."""
    lines = [
        f"Wio-Work: {work}",
        f"Wio-Action: {action}",
        f"Wio-Stage: {stage}",
    ]
    if result is not None:
        lines.append(f"Wio-Result: {result}")
    if judge is not None:
        lines.append(f"Wio-Judge: {judge}")
    return "\n".join(lines)


def _config_with_refs() -> Config:
    """Build a config with `define` and `publish` using distinct completion refs."""
    return Config(
        actions=frozendict(
            {
                "define": Action(
                    description="Define a Work.",
                    completion_ref="refs/remotes/origin/main",
                ),
                "deliver": Action(
                    description="Deliver a Work.",
                    after=("define",),
                    invalidated_by=("amend",),
                    completion_ref="refs/remotes/origin/main",
                ),
                "publish": Action(
                    description="Publish a Work.",
                    completion_ref="refs/heads/releases",
                ),
                "amend": Action(
                    description="Amend a Work.",
                    on_demand=True,
                ),
            }
        ),
        stages=frozendict(
            {
                "define": Stage(goal="Write contract."),
                "review": Stage(goal="Review.", gate=True),
                "confirm": Stage(goal="Confirm.", gate=True, judge="human"),
                "build": Stage(goal="Build."),
                "ship": Stage(goal="Ship."),
                "amend": Stage(goal="Amend."),
            }
        ),
    )


def _work(pipelines: dict[str, tuple[str, ...]]) -> WorkSummary:
    """Build a single `WorkSummary` for `abc123`."""
    return WorkSummary(
        id="abc123",
        title="Sample",
        parent_id=None,
        depends_on=(),
        pipelines=frozendict(pipelines),
    )


# --- AC-1: An action can declare its completion ref ---


def test_two_independent_destinations_accepted_and_shown(tmp_path: Path) -> None:
    """`wio config check` and `show --json` accept and expose distinct refs."""
    # Given a config where define and publish configure distinct completion_ref values
    cfg_path = tmp_path / ".agents" / "wio" / "config.toml"
    cfg_path.parent.mkdir(parents=True)
    cfg_path.write_text(
        """
[actions.define]
description = "Define."
completion_ref = "refs/remotes/origin/main"

[actions.publish]
description = "Publish."
completion_ref = "refs/heads/releases"
""".lstrip(),
        encoding="utf-8",
    )
    files = LocalFileSystem()

    # When config check and config show --json run
    loaded = load_config(_FakeRepo(tmp_path), files)
    assert loaded.config is not None
    shown = json.loads(
        json.dumps(as_object(settings_of(loaded.config, loaded.sources)))
    )

    # Then check accepts both and show --json exposes each exact string independently
    assert [d for d in loaded.diagnostics if d.severity == "error"] == []
    assert shown["actions.define.completion_ref"]["value"] == "refs/remotes/origin/main"
    assert shown["actions.publish.completion_ref"]["value"] == "refs/heads/releases"


@pytest.mark.parametrize(
    "raw_value",
    [
        '["refs/heads/main"]',
        '"HEAD"',
        '"refs/heads/main~1"',
        '"refs/heads/*"',
        '"refs/heads/foo..bar"',
        '"refs/heads/main.lock"',
        '"refs/"',
        '"deadbeefdeadbeefdeadbeefdeadbeefdeadbeef"',
    ],
)
def test_invalid_completion_ref_rejected(tmp_path: Path, raw_value: str) -> None:
    """Invalid types and revision syntax are rejected and name `completion_ref`."""
    # Given a config with an invalid completion_ref value
    cfg_path = tmp_path / ".agents" / "wio" / "config.toml"
    cfg_path.parent.mkdir(parents=True)
    cfg_path.write_text(
        f"""
[actions.define]
description = "Define."
completion_ref = {raw_value}
""".lstrip(),
        encoding="utf-8",
    )
    # When config check runs
    loaded = load_config(_FakeRepo(tmp_path), LocalFileSystem())
    errors = [d for d in loaded.diagnostics if d.severity == "error"]

    # Then it rejects the input and identifies actions.define.completion_ref
    assert errors
    assert any("actions.define.completion_ref" in d.where for d in errors)


def test_is_valid_completion_ref_boundary_cases() -> None:
    """`is_valid_completion_ref` accepts exact refs under `refs/` and rejects others."""
    # Given valid and invalid ref strings
    valid = ["refs/remotes/origin/main", "refs/heads/releases", "refs/tags/v1.0"]
    invalid = [
        "HEAD",
        "main",
        "refs/",
        "refs/heads/main/",
        "refs/heads/main.",
        "refs/heads/.hidden",
        "refs/heads/@",
        "refs/heads/a@{0}",
        "refs/heads/a b",
        "refs/heads/a\x01b",
    ]

    # When validated
    # Then valid refs pass and invalid refs fail
    assert all(is_valid_completion_ref(ref) for ref in valid)
    assert not any(is_valid_completion_ref(ref) for ref in invalid)


# --- AC-2: Landing requires the current effective completion on both histories ---


def test_local_incomplete_short_circuits_before_reading_ref() -> None:
    """An incomplete local run returns `local_incomplete` without reading the ref."""
    # Given HEAD has stage 1 but pending final gate, and the ref has an older run
    c1 = _commit("1" * 40, _record("abc123", "define", "define"))
    history = _FakeHistory(logs={"HEAD": (c1,)})
    snapshots = RevisionSnapshots(history, "scan")
    work = _work({"define": ("define", "review")})

    # When evaluate_action_completion runs
    result = evaluate_action_completion(
        work, "define", snapshots, _config_with_refs(), frozenset()
    )

    # Then outcome is local_incomplete, local_complete is False, and ref is untouched
    assert result.outcome == "local_incomplete"
    assert result.local_complete is False
    assert history.rev_parse_calls == []


def test_auto_mode_zero_records_returns_no_stage_records_before_ref_check() -> None:
    """Bypassing a lone human gate with zero records yields `no_stage_records`."""
    # Given a regular action with only a human gate and an absent completion ref
    history = _FakeHistory(logs={"HEAD": ()})
    snapshots = RevisionSnapshots(history, "scan")
    work = _work({"define": ("confirm",)})

    # When evaluate_action_completion runs in auto mode
    result = evaluate_action_completion(
        work, "define", snapshots, _config_with_refs(), frozenset(), auto=True
    )

    # Then outcome is no_stage_records, local_complete is True, and ref is not read
    assert result.outcome == "no_stage_records"
    assert result.local_complete is True
    assert history.rev_parse_calls == []


def test_squash_merged_checkout_is_landed() -> None:
    """A squash commit shared by HEAD and the ref establishes `landed`."""
    # Given the ref has a squash commit with folded records and an unrelated tip,
    # and HEAD is based on that squash commit
    squash = _commit(
        "a" * 40,
        _record("abc123", "define", "define"),
        _record("abc123", "define", "review", result="pass", judge="agent"),
    )
    later = _commit("b" * 40, "Wio-Work: none")
    history = _FakeHistory(
        refs={"refs/remotes/origin/main": later.id},
        logs={
            "HEAD": (squash,),
            later.id: (later, squash),
        },
    )
    snapshots = RevisionSnapshots(history, "scan")
    work = _work({"define": ("define", "review")})

    # When evaluate_action_completion runs
    result = evaluate_action_completion(
        work, "define", snapshots, _config_with_refs(), frozenset()
    )

    # Then the run is landed
    assert result.outcome == "landed"
    assert result.local_complete is True


def test_pre_squash_source_branch_is_awaiting_ref() -> None:
    """Pre-squash commits at HEAD do not match a squash commit on the ref."""
    # Given HEAD has original commits and the ref has a squash commit with same trailers
    c1 = _commit("1" * 40, _record("abc123", "define", "define"))
    c2 = _commit(
        "2" * 40, _record("abc123", "define", "review", result="pass", judge="agent")
    )
    squash = _commit(
        "a" * 40,
        _record("abc123", "define", "define"),
        _record("abc123", "define", "review", result="pass", judge="agent"),
    )
    history = _FakeHistory(
        refs={"refs/remotes/origin/main": squash.id},
        logs={"HEAD": (c2, c1), squash.id: (squash,)},
    )
    snapshots = RevisionSnapshots(history, "scan")
    work = _work({"define": ("define", "review")})

    # When evaluate_action_completion runs
    result = evaluate_action_completion(
        work, "define", snapshots, _config_with_refs(), frozenset()
    )

    # Then outcome is awaiting_ref
    assert result.outcome == "awaiting_ref"
    assert result.local_complete is True


def test_each_action_checked_at_its_own_ref() -> None:
    """Two actions on the same branch are verified against their own refs."""
    # Given define and publish records on HEAD, with only define's ref updated
    c1 = _commit(
        "1" * 40,
        _record("abc123", "define", "define"),
        _record("abc123", "publish", "ship"),
    )
    other = _commit("2" * 40, "Wio-Work: none")
    history = _FakeHistory(
        refs={
            "refs/remotes/origin/main": c1.id,
            "refs/heads/releases": other.id,
        },
        logs={"HEAD": (c1,), c1.id: (c1,), other.id: (other,)},
    )
    snapshots = RevisionSnapshots(history, "scan")
    work = _work({"define": ("define",), "publish": ("ship",)})
    cfg = _config_with_refs()

    # When both actions are evaluated
    define_res = evaluate_action_completion(work, "define", snapshots, cfg, frozenset())
    publish_res = evaluate_action_completion(
        work, "publish", snapshots, cfg, frozenset()
    )

    # Then define is landed and publish is awaiting_ref
    assert define_res.outcome == "landed"
    assert publish_res.outcome == "awaiting_ref"


def test_revert_on_ref_invalidates_completion() -> None:
    """A revert of the final record's commit on the ref makes outcome `awaiting_ref`."""
    # Given HEAD and ref share a completed run, and ref has a revert of that commit
    c1 = _commit("1" * 40, _record("abc123", "define", "define"))
    revert = Commit(id="9" * 40, message=f"Revert\n\nThis reverts commit {c1.id}.\n")
    snapshots = RevisionSnapshots(
        _FakeHistory(
            refs={"refs/remotes/origin/main": revert.id},
            logs={"HEAD": (c1,), revert.id: (revert, c1)},
        ),
        "scan",
    )

    # When evaluate_action_completion runs
    result = evaluate_action_completion(
        _work({"define": ("define",)}),
        "define",
        snapshots,
        _config_with_refs(),
        frozenset(),
    )

    # Then outcome is awaiting_ref
    assert result.outcome == "awaiting_ref"


def test_invalidation_on_ref_supersedes_shared_run() -> None:
    """A newer `invalidated_by` record on the ref makes the run `awaiting_ref`."""
    # Given HEAD and ref share a completed deliver run, and ref has a newer amend
    c1 = _commit("1" * 40, _record("abc123", "deliver", "build"))
    amend = _commit("2" * 40, _record("abc123", "amend", "amend"))
    history = _FakeHistory(
        refs={"refs/remotes/origin/main": amend.id},
        logs={"HEAD": (c1,), amend.id: (amend, c1)},
    )

    # When deliver is evaluated
    result = evaluate_action_completion(
        _work({"deliver": ("build",), "amend": ("amend",)}),
        "deliver",
        RevisionSnapshots(history, "scan"),
        _config_with_refs(),
        frozenset(),
    )

    # Then outcome is awaiting_ref
    assert result.outcome == "awaiting_ref"


def test_auto_mode_with_earlier_stage_records_still_requires_ref() -> None:
    """Bypassing the final human gate still requires earlier records to land."""
    # Given HEAD has stage 1 recorded and auto mode bypasses the final human gate
    c1 = _commit("1" * 40, _record("abc123", "define", "define"))
    other = _commit("2" * 40, "Wio-Work: none")
    history = _FakeHistory(
        refs={"refs/remotes/origin/main": other.id},
        logs={"HEAD": (c1,), other.id: (other,)},
    )
    snapshots = RevisionSnapshots(history, "scan")
    work = _work({"define": ("define", "confirm")})

    # When evaluate_action_completion runs in auto mode
    result = evaluate_action_completion(
        work, "define", snapshots, _config_with_refs(), frozenset(), auto=True
    )

    # Then outcome is awaiting_ref and local_complete is True
    assert result.outcome == "awaiting_ref"
    assert result.local_complete is True


# --- AC-3: Unreadable refs yield a distinct outcome ---


def test_unfetched_ref_yields_ref_unavailable() -> None:
    """An absent ref returns `ref_unavailable` while keeping `local_complete=True`."""
    # Given a locally complete run with records and an absent remote-tracking ref
    c1 = _commit("1" * 40, _record("abc123", "define", "define"))
    history = _FakeHistory(logs={"HEAD": (c1,)})
    snapshots = RevisionSnapshots(history, "scan")
    work = _work({"define": ("define",)})

    # When evaluate_action_completion runs
    result = evaluate_action_completion(
        work, "define", snapshots, _config_with_refs(), frozenset()
    )

    # Then outcome is ref_unavailable, ref is named, and local_complete is True
    assert result.outcome == "ref_unavailable"
    assert result.ref == "refs/remotes/origin/main"
    assert result.local_complete is True


def test_identical_records_from_different_runs_yield_awaiting_ref() -> None:
    """Identical trailer values in different commits do not match as landed."""
    # Given the ref has an older run and HEAD has a later run with identical trailers
    older = _commit("1" * 40, _record("abc123", "define", "define"))
    newer = _commit("2" * 40, _record("abc123", "define", "define"))
    history = _FakeHistory(
        refs={"refs/remotes/origin/main": older.id},
        logs={"HEAD": (newer, older), older.id: (older,)},
    )
    snapshots = RevisionSnapshots(history, "scan")

    # When evaluate_action_completion runs
    result = evaluate_action_completion(
        _work({"define": ("define",)}),
        "define",
        snapshots,
        _config_with_refs(),
        frozenset(),
    )

    # Then outcome is awaiting_ref
    assert result.outcome == "awaiting_ref"


def test_snapshot_cache_resolves_each_ref_and_commit_once() -> None:
    """`RevisionSnapshots` caches both ref resolution and commit history walks."""
    # Given two refs pointing to the same commit and one unreadable commit
    c1 = _commit("1" * 40, _record("abc123", "define", "define"))
    history = _FakeHistory(
        refs={
            "refs/remotes/origin/main": c1.id,
            "refs/heads/releases": c1.id,
            "refs/heads/broken": "f" * 40,
        },
        logs={"HEAD": (c1,), c1.id: (c1,)},
    )
    snapshots = RevisionSnapshots(history, "scan")

    # When refs are queried repeatedly
    first = snapshots.ref("refs/remotes/origin/main")
    second = snapshots.ref("refs/remotes/origin/main")
    alias = snapshots.ref("refs/heads/releases")
    broken = snapshots.ref("refs/heads/broken")

    # Then each ref is rev_parsed once, shared commit walked once, broken returns None
    assert first == second == alias
    assert broken is None
    assert history.rev_parse_calls == [
        "refs/remotes/origin/main",
        "refs/heads/releases",
        "refs/heads/broken",
    ]
    assert history.first_parents_calls == [c1.id, "f" * 40]


def test_evaluate_action_completion_rejects_unconfigured_action() -> None:
    """Calling `evaluate_action_completion` without a `completion_ref` raises."""
    # Given an action with no completion_ref configured
    snapshots = RevisionSnapshots(_FakeHistory(logs={"HEAD": ()}), "scan")

    # When evaluate_action_completion is called for that action
    # Then ValueError is raised
    with pytest.raises(ValueError, match="no configured completion_ref"):
        evaluate_action_completion(
            _work({"amend": ("amend",)}),
            "amend",
            snapshots,
            _config_with_refs(),
            frozenset(),
        )


def test_on_demand_action_without_run_is_local_incomplete() -> None:
    """An unstarted on-demand action with a completion ref is `local_incomplete`."""
    # Given an on-demand action with a completion_ref and no records at HEAD
    cfg = Config(
        actions=frozendict(
            {
                "audit": Action(
                    description="Audit.",
                    on_demand=True,
                    completion_ref="refs/remotes/origin/main",
                ),
            }
        ),
        stages=frozendict({"audit": Stage(goal="Audit.")}),
    )
    snapshots = RevisionSnapshots(_FakeHistory(logs={"HEAD": ()}), "scan")

    # When evaluate_action_completion runs
    result = evaluate_action_completion(
        _work({"audit": ("audit",)}), "audit", snapshots, cfg, frozenset()
    )

    # Then outcome is local_incomplete
    assert result.outcome == "local_incomplete"
    assert result.local_complete is False


def test_revision_snapshots_reuses_head_when_ref_matches_head_commit() -> None:
    """A `ref()` resolving to `HEAD`'s tip commit reuses the cached `HEAD` snapshot."""
    # Given a history where `refs/remotes/origin/main` points to `HEAD`'s tip commit
    c1 = _commit("a" * 40, _record("abc123", "define", "define"))
    history = _FakeHistory(
        refs={"refs/remotes/origin/main": c1.id},
        logs={"HEAD": (c1,)},
    )
    snapshots = RevisionSnapshots(history, "scan")

    # When `head()` is read first and `ref()` resolves to the same commit
    head = snapshots.head()
    ref = snapshots.ref("refs/remotes/origin/main")

    # Then `ref()` reuses `head()` without re-walking or `rev_parse("HEAD")`
    assert ref == head
    assert history.first_parents_calls == ["HEAD"]
    assert history.rev_parse_calls == ["refs/remotes/origin/main"]


def test_revision_snapshots_walks_ref_when_ref_differs_from_head_commit() -> None:
    """A `ref()` resolving to a different commit than `HEAD` still walks that commit."""
    # Given `HEAD` ahead of `refs/remotes/origin/main`
    c1 = _commit("a" * 40, _record("abc123", "define", "define"))
    c2 = _commit("b" * 40, _record("abc123", "deliver", "build"))
    history = _FakeHistory(
        refs={"refs/remotes/origin/main": c1.id},
        logs={"HEAD": (c2, c1), c1.id: (c1,)},
    )
    snapshots = RevisionSnapshots(history, "scan")

    # When `head()` and `ref()` are both queried
    head = snapshots.head()
    ref = snapshots.ref("refs/remotes/origin/main")

    # Then `ref()` walks `c1.id` and returns only `c1`'s records
    assert len(head) == 2
    assert ref == (head[0],)
    assert history.first_parents_calls == ["HEAD", c1.id]
