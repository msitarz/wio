# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.describe` workflow overview and command invariants."""

from dataclasses import FrozenInstanceError, asdict

import pytest

from wio.describe import (
    EngineDescription,
    WorkflowStep,
    describe_command,
    describe_engine,
)


def test_engine_description_workflow_defaults_to_empty_and_is_frozen() -> None:
    """`EngineDescription.workflow` defaults to `()` and holds frozen steps."""
    # Given a custom WorkflowStep and the live engine description
    engine = describe_engine()
    step = WorkflowStep(name="Bootstrap", summary="Initialize config with wio init.")

    # When constructing an EngineDescription with default and explicit workflow
    with_default = EngineDescription(
        version=engine.version,
        summary=engine.summary,
        exit_codes=engine.exit_codes,
        concepts=engine.concepts,
        commands=engine.commands,
    )
    with_workflow = EngineDescription(
        version=engine.version,
        summary=engine.summary,
        exit_codes=engine.exit_codes,
        concepts=engine.concepts,
        commands=engine.commands,
        workflow=(step,),
    )

    # Then default is (), registry populates workflow, and steps are frozen
    assert with_default.workflow == ()
    assert engine.workflow
    assert with_workflow.workflow == (step,)
    assert asdict(with_workflow)["workflow"] == (
        {"name": "Bootstrap", "summary": "Initialize config with wio init."},
    )
    with pytest.raises(FrozenInstanceError):
        step.name = "Mutated"  # type: ignore[misc]


def test_describe_engine_concepts_define_action_and_stage_accurately() -> None:
    """Action and Stage describe project configuration and gate constraints."""
    # Given the engine overview
    engine = describe_engine()
    # When looking up its action and stage concepts
    concepts = {item.name: item.summary for item in engine.concepts}
    # Then they describe configuration and the different gate requirements
    assert "[actions]" in concepts["Action"]
    assert "no actions are built in" in concepts["Action"]
    for term in (
        "gate = true",
        "result",
        'session = "fresh"',
        'judge = "human"',
        "goal",
        "skill",
        "WIO_AUTO",
    ):
        assert term in concepts["Stage"]


def test_describe_engine_workflow_covers_bootstrap_loop_boundaries_and_gates() -> None:
    """The workflow covers setup, progression, state, and review semantics."""
    # Given the engine overview
    engine = describe_engine()
    # When looking up workflow sections
    steps = {step.name: step.summary for step in engine.workflow}
    # Then each section explains the relevant operations and state
    for term in (
        "wio init",
        "[works.defaults.actions]",
        ".agents/skills/",
        "--no-skills",
        "--skills-symlink-claude",
        ".claude/skills/",
        "wio contracts new",
        "templates",
        "rulesets",
        "roots",
        "wio lock",
        "wio check",
        "--example",
        "$TMPDIR/wio/describe/",
        "note:",
        "stderr",
        "--inline",
        "--output",
    ):
        assert term in steps["Bootstrap"]
    for term in (
        "wio next",
        "wio context",
        "temporary file",
        "note:",
        "stderr",
        "--inline",
        "--output",
        "wio trailers",
        "commit",
        "wio trailers none",
        "wio trailers fold",
    ):
        assert term in steps["Runtime loop"]
    for term in (
        "static",
        "git commit trailers",
        "$WIO_HOME/log/",
        "~/.agents/wio/log/",
        "WIO_*",
        "git rm",
        "Wio-Work: none",
    ):
        assert term in steps["State boundaries"]
    for term in (
        "--result",
        "git commit --allow-empty",
        "wio log review",
        "does not advance",
        "WIO_AUTO",
        "Wio-Judge: human",
        "agent-judged",
        "non-`pass`",
    ):
        assert term in steps["Gates and reviews"]


def test_describe_command_invariants_cover_workflow_commands() -> None:
    """Workflow commands expose their key operational guarantees."""
    # Given the workflow commands and their required semantics
    expected = {
        "check": (
            "once per invocation",
            "canonical order",
            "absent `.agents/wio/wio.lock`",
            "without running downstream checks",
            "natural path order",
            "error, warning, note",
            "`All checks pass.`",
            "`--json`",
        ),
        "contracts": ("git rm", "Wio-Work: none"),
        "init": (
            "[works.defaults.actions]",
            ".agents/skills/<name>/SKILL.md",
            "--no-skills",
            "--skills-symlink-claude",
            "claude-code",
            "overwrites",
            "outside a git",
        ),
        "next": (
            "git commit `Wio-*`",
            "working tree or event log",
            "preceding",
            "first stage",
            "Wio-Judge: human",
            "Wio-Result: pass",
            "WIO_AUTO",
            "non-`pass`",
            "on_demand",
        ),
        "context": (
            "wio.lock",
            "non-blockingly",
            "stderr",
            "exit 0",
            "goal",
            "SKILL.md",
            "human",
            "WIO_AUTO",
            "after delivery succeeds",
            "mutually exclusive",
            "recording a context event",
            "<= threshold",
            "note:",
            "--inline",
            "omit the note",
        ),
        "describe": (
            "$TMPDIR/wio/describe/",
            "note:",
            "stderr",
            "--inline",
            "omit the note",
        ),
        "log": (
            "$WIO_HOME/log/",
            "~/.agents/wio/log/",
            "WIO_*",
            "log.record_env_vars",
            "resolve `parent` and `root` independently",
            "equal to `session`",
            "raw configured variables stay in `ids`",
            "git history",
            "does not advance",
            "latest review per judge and reviewed commit",
            "`harness`, `session`, `parent`, `root`, and `matches`",
            '`(parent "<p>", root "<r>")`',
            '`(parent "<p>")`',
            '`(root "<r>")`',
        ),
        "trailers": (
            "required on gates",
            "forbidden on non-gates",
            "--judge",
            "defaults to `agent`",
            "--cite",
            "requires `--result`",
            "review event",
            "optional whitespace around commas",
            "one commit paragraph",
            "git commit --allow-empty",
            "--require",
            "Merge ",
            "Revert ",
            "Reapply ",
            "fixup! ",
            "squash! ",
        ),
        "lock": ("exits 1", "malformed", "2 on invalid config", "non-blockingly"),
    }
    # When describing each command
    descriptions = {
        name: " ".join(describe_command(name).invariants) for name in expected
    }
    # Then every required behavioral distinction is exposed
    for name, terms in expected.items():
        for term in terms:
            assert term in descriptions[name], (name, term)
