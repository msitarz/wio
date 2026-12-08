# SPDX-License-Identifier: Apache-2.0
"""Unit tests for guiding dependent actions through publication."""

import json
from argparse import Namespace
from dataclasses import dataclass, field
from io import StringIO
from typing import TYPE_CHECKING, TextIO

from wio.models.commits import Commit
from wio.models.config import Action, Config, Stage
from wio.next.command import NextCommand
from wio.next.completion import RevisionSnapshots
from wio.next.render import render_step, render_steps
from wio.next.state import WorkSummary, evaluate_next

if TYPE_CHECKING:
    from pathlib import Path


@dataclass
class _FakeHistory:
    """In-memory `History` double for publication blocker tests."""

    refs: dict[str, str] = field(default_factory=dict)
    logs: dict[str, tuple[Commit, ...]] = field(default_factory=dict)

    def rev_parse(self, revision: str) -> str:
        """Resolve `revision` or raise `ValueError`."""
        if revision not in self.refs:
            msg = f"unknown revision: {revision}"
            raise ValueError(msg)
        return self.refs[revision]

    def history(self, revision_range: str) -> tuple[Commit, ...]:
        """Unused."""
        del revision_range
        return ()

    def first_parents(self, revision: str) -> tuple[Commit, ...]:
        """Return newest-first commits for `revision`."""
        return self.logs.get(revision, ())

    def list_files(self, revision: str) -> tuple[Path, ...]:
        """Unused."""
        del revision
        return ()

    def show(self, revision: str, path: Path) -> str | None:
        """Unused."""
        del revision, path
        return None


@dataclass
class _FakeSettings:
    """In-memory `Settings` double returning a fixed `Config`."""

    config: Config

    def load(self) -> Config:
        """Return the configured `Config`."""
        return self.config


@dataclass
class _FakeWorks:
    """In-memory `WorkSource` double returning fixed `WorkSummary` items."""

    items: tuple[WorkSummary, ...]

    def load(self) -> tuple[WorkSummary, ...]:
        """Return the configured `WorkSummary` items."""
        return self.items


@dataclass
class _MemoryStdio:
    """In-memory `Stdio` streams."""

    stdin: TextIO = field(default_factory=StringIO)
    stdout: TextIO = field(default_factory=StringIO)
    stderr: TextIO = field(default_factory=StringIO)


def _commit(sha: str, *blocks: str) -> Commit:
    """Build a commit whose message joins `blocks` with blank lines."""
    return Commit(id=sha, message=f"chore: {sha[:7]}\n\n" + "\n\n".join(blocks) + "\n")


def _record(work: str, action: str, stage: str) -> str:
    """Format one non-gate `Wio-*` trailer block."""
    return f"Wio-Work: {work}\nWio-Action: {action}\nWio-Stage: {stage}"


def _base_config() -> Config:
    """Config with `define` (completion_ref) -> `deliver`."""
    return Config(
        actions=frozendict(
            {
                "define": Action(
                    description="Define.",
                    completion_ref="refs/remotes/origin/main",
                ),
                "deliver": Action(
                    description="Deliver.",
                    after=("define", "@dependencies:deliver", "@descendants:deliver"),
                ),
            }
        ),
        stages=frozendict(
            {
                "define": Stage(goal="Write contract."),
                "build": Stage(goal="Build."),
            }
        ),
    )


def _run_next(
    config: Config,
    works: tuple[WorkSummary, ...],
    history: _FakeHistory,
    *,
    work_id: str | None = None,
    as_json: bool = False,
) -> str:
    """Invoke `NextCommand.run` and return stdout."""
    stdio = _MemoryStdio()
    cmd = NextCommand(
        settings=_FakeSettings(config),
        history=history,
        works=_FakeWorks(works),
    )
    assert cmd.run(Namespace(work=work_id, json=as_json), stdio) == 0
    assert isinstance(stdio.stdout, StringIO)
    return stdio.stdout.getvalue()


def _alpha_work(pipelines: dict[str, tuple[str, ...]]) -> WorkSummary:
    """Build a standard `aaa111` WorkSummary."""
    return WorkSummary("aaa111", "Alpha", None, (), frozendict(pipelines))


def test_local_stages_finish_before_ref_exists() -> None:
    """First action remains ready even when its completion ref is absent locally."""
    # Given a Work whose first action has not run and whose ref is absent
    work = _alpha_work({"define": ("define",), "deliver": ("build",)})
    history = _FakeHistory(logs={"HEAD": ()})

    # When wio next aaa111 --json runs
    data = json.loads(
        _run_next(_base_config(), (work,), history, work_id="aaa111", as_json=True)
    )

    # Then it proposes define with a wio context command
    assert data["status"] == "ready"
    assert data["action"] == "define"
    assert data["command"] == "wio context aaa111 define define"
    assert "completion_blockers" not in data


def test_explicit_after_waits_for_landing_then_advances() -> None:
    """Dependent action is blocked until the producing run lands on the ref."""
    # Given define is locally complete at HEAD, not yet on origin/main
    c1 = _commit("1" * 40, _record("aaa111", "define", "define"))
    other = _commit("2" * 40, "Wio-Work: none")
    work = _alpha_work({"define": ("define",), "deliver": ("build",)})
    before = _FakeHistory(
        refs={"refs/remotes/origin/main": other.id},
        logs={"HEAD": (c1,), other.id: (other,)},
    )
    after = _FakeHistory(
        refs={"refs/remotes/origin/main": c1.id},
        logs={"HEAD": (c1,), c1.id: (c1,)},
    )

    # When wio next aaa111 --json runs before and after landing
    blocked = json.loads(
        _run_next(_base_config(), (work,), before, work_id="aaa111", as_json=True)
    )
    ready = json.loads(
        _run_next(_base_config(), (work,), after, work_id="aaa111", as_json=True)
    )

    # Then before landing it is blocked with null command; after landing it is ready
    assert blocked["status"] == "blocked"
    assert blocked["command"] is None
    assert blocked["completion_blockers"] == [
        {
            "work_id": "aaa111",
            "action": "define",
            "ref": "refs/remotes/origin/main",
            "reason": "awaiting_ref",
        }
    ]
    assert ready["status"] == "ready"
    assert ready["action"] == "deliver"
    assert ready["command"] == "wio context aaa111 deliver build"
    assert "completion_blockers" not in ready


def test_scoped_dependency_and_descendant_completion_blockers() -> None:
    """Scoped `@dependencies` and `@descendants` report producing Work and ref."""
    # Given dep and child have locally complete build with pending ref
    cfg = Config(
        actions=frozendict(
            {
                "build": Action(
                    description="Build.",
                    completion_ref="refs/remotes/origin/main",
                ),
                "integrate": Action(
                    description="Integrate.",
                    after=("@dependencies:build", "@descendants:build"),
                ),
            }
        ),
        stages=frozendict({"build": Stage(goal="Build."), "int": Stage(goal="Int.")}),
    )
    c1 = _commit(
        "1" * 40,
        _record("dep111", "build", "build"),
        _record("chd222", "build", "build"),
    )
    other = _commit("2" * 40, "Wio-Work: none")
    dep = WorkSummary("dep111", "Dep", None, (), frozendict({"build": ("build",)}))
    parent = WorkSummary(
        "par000", "Parent", None, ("dep111",), frozendict({"integrate": ("int",)})
    )
    child = WorkSummary(
        "chd222", "Child", "par000", (), frozendict({"build": ("build",)})
    )
    history = _FakeHistory(
        refs={"refs/remotes/origin/main": other.id},
        logs={"HEAD": (c1,), other.id: (other,)},
    )

    # When wio next par000 --json runs
    data = json.loads(
        _run_next(cfg, (dep, parent, child), history, work_id="par000", as_json=True)
    )

    # Then par000 is blocked on both chd222 and dep111, sorted by work_id
    assert data["status"] == "blocked"
    assert data["blocked_by"] == ["chd222", "dep111"]
    assert data["completion_blockers"] == [
        {
            "work_id": "chd222",
            "action": "build",
            "ref": "refs/remotes/origin/main",
            "reason": "awaiting_ref",
        },
        {
            "work_id": "dep111",
            "action": "build",
            "ref": "refs/remotes/origin/main",
            "reason": "awaiting_ref",
        },
    ]


def test_terminal_action_awaits_publication() -> None:
    """A locally complete last action with a pending ref reports blocked, not done."""
    # Given a single-action Work whose action is locally complete with pending ref
    c1 = _commit("1" * 40, _record("aaa111", "define", "define"))
    other = _commit("2" * 40, "Wio-Work: none")
    work = _alpha_work({"define": ("define",)})
    history = _FakeHistory(
        refs={"refs/remotes/origin/main": other.id},
        logs={"HEAD": (c1,), other.id: (other,)},
    )

    # When both aggregate and targeted wio next run
    agg = json.loads(_run_next(_base_config(), (work,), history, as_json=True))
    tgt = json.loads(
        _run_next(_base_config(), (work,), history, work_id="aaa111", as_json=True)
    )

    # Then both report blocked with action=None, command=None, and the ref blocker
    assert len(agg) == 1
    assert agg[0] == tgt
    assert tgt["status"] == "blocked"
    assert tgt["action"] is None
    assert tgt["command"] is None
    assert tgt["completion_blockers"][0]["reason"] == "awaiting_ref"


def test_aggregate_includes_waiting_work_alongside_ready_work_and_renders_text() -> (
    None
):
    """Aggregate listing shows both waiting and ready Works in text and JSON."""
    # Given one waiting Work and one unrelated ready Work
    c1 = _commit("1" * 40, _record("aaa111", "define", "define"))
    other = _commit("2" * 40, "Wio-Work: none")
    w1 = WorkSummary(
        "aaa111",
        "Waiting",
        None,
        (),
        frozendict({"define": ("define",), "deliver": ("build",)}),
    )
    w2 = WorkSummary("bbb222", "Ready", None, (), frozendict({"define": ("define",)}))
    history = _FakeHistory(
        refs={"refs/remotes/origin/main": other.id},
        logs={"HEAD": (c1,), other.id: (other,)},
    )

    # When aggregate wio next runs in text and JSON
    text = _run_next(_base_config(), (w1, w2), history, as_json=False)
    items = json.loads(_run_next(_base_config(), (w1, w2), history, as_json=True))

    # Then both Works appear, with actionable ref text and ready command intact
    assert [item["work_id"] for item in items] == ["aaa111", "bbb222"]
    assert items[0]["status"] == "blocked"
    assert items[1]["status"] == "ready"
    assert "refs/remotes/origin/main" in text
    assert "awaiting_ref" in text
    assert "wio context bbb222 define define" in text


def test_missing_ref_renders_ref_unavailable_and_fetch_advice() -> None:
    """An absent ref renders `ref_unavailable` and advises fetching it."""
    # Given a locally complete define and an unfetched ref
    c1 = _commit("1" * 40, _record("aaa111", "define", "define"))
    work = WorkSummary(
        "aaa111",
        "Alpha",
        None,
        (),
        frozendict({"define": ("define",), "deliver": ("build",)}),
    )
    history = _FakeHistory(logs={"HEAD": (c1,)})

    # When wio next aaa111 runs in text and JSON
    text = _run_next(_base_config(), (work,), history, work_id="aaa111", as_json=False)
    data = json.loads(
        _run_next(_base_config(), (work,), history, work_id="aaa111", as_json=True)
    )

    # Then JSON uses ref_unavailable and text advises checking or fetching the ref
    assert data["completion_blockers"][0]["reason"] == "ref_unavailable"
    assert "ref_unavailable" in text
    assert "fetch" in text


def test_render_advice_for_local_incomplete_and_no_stage_records() -> None:
    """Text renderer formats actionable advice for all completion blocker reasons."""
    # Given an unstarted on-demand action and a bypassed human gate
    cfg = Config(
        actions=frozendict(
            {
                "audit": Action(
                    description="Audit.",
                    on_demand=True,
                    completion_ref="refs/remotes/origin/main",
                ),
                "gate": Action(
                    description="Gate.",
                    completion_ref="refs/remotes/origin/main",
                ),
                "ship": Action(
                    description="Ship.",
                    after=("audit", "gate"),
                ),
            }
        ),
        stages=frozendict(
            {
                "audit": Stage(goal="Audit."),
                "confirm": Stage(goal="Confirm.", gate=True, judge="human"),
                "ship": Stage(goal="Ship."),
            }
        ),
    )
    work = WorkSummary(
        "aaa111",
        "Alpha",
        None,
        (),
        frozendict({"audit": ("audit",), "gate": ("confirm",), "ship": ("ship",)}),
    )
    snapshots = RevisionSnapshots(_FakeHistory(logs={"HEAD": ()}), "scan")

    # When evaluate_next runs in auto mode and renders text
    steps = evaluate_next((work,), (), cfg, auto=True, snapshots=snapshots)
    text = render_step(steps[0], as_json=False)
    rendered_all = render_steps(steps, as_json=False)

    # Then both local_incomplete and no_stage_records advice appear
    assert "local_incomplete" in text
    assert "finish `audit` locally" in text
    assert "no_stage_records" in text
    assert "recorded stage evidence" in text
    assert "aaa111" in rendered_all
