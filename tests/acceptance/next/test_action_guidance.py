# SPDX-License-Identifier: Apache-2.0
"""Acceptance scenarios for configured action guidance."""

import json
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
import tomli_w

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio
    from tests.sandbox import Sandbox

_CONFIG_PATH = ".agents/wio/config.toml"
_WORK_PATH = ".agents/wio/works/sample/README.md"
_WORK = b"""\
<!-- wio
id = "aaa111"
-->
# Sample Work
"""
_CONFIG = b'''\
[works.defaults.actions]
define = ["write", "review"]
deliver = ["build"]

[actions.define]
description = "Define the Work."
prolog = """Use a worktree.
Set up the environment."""
epilog = "Open the contract PR."

[actions.deliver]
description = "Deliver the Work."
after = ["define"]
prolog = "Use a delivery worktree."
epilog = "Open the delivery PR."

[stages.write]
goal = "Write the contract."
[stages.review]
goal = "Review the contract."
gate = true
session = "fresh"
[stages.build]
goal = "Build the deliverable."
[stages.verify]
goal = "Verify delivery."
gate = true
[stages.confirm]
gate = true
judge = "human"
'''
_DEFINE = {
    "action": "define",
    "instruction": "Open the contract PR.",
    "available": True,
}
_DELIVER = {
    "action": "deliver",
    "instruction": "Open the delivery PR.",
    "available": False,
}


def _setup(wio: Wio, config: bytes = _CONFIG, work: bytes = _WORK) -> None:
    """Commit a repository with the specified config and one active Work."""
    wio.fixture("config/rich")
    wio.put(_CONFIG_PATH, config)
    wio.put(_WORK_PATH, work)
    wio.commit("Initialize Work")


def _record(wio: Wio, action: str, stage: str, result: str = "") -> None:
    """Commit an effective stage record, with an optional gate result."""
    gate = f"\nWio-Result: {result}" if result else ""
    if stage == "confirm":
        gate += "\nWio-Judge: human"
    wio.commit(
        f"{action}: {stage}\n\nWio-Work: aaa111\nWio-Action: {action}\n"
        f"Wio-Stage: {stage}{gate}",
        empty=True,
    )


def _finish_define(wio: Wio) -> None:
    """Record a successful definition."""
    _record(wio, "define", "write")
    _record(wio, "define", "review", "pass")


def _both_text(wio: Wio) -> tuple[str, str]:
    """Get rendered aggregate and targeted advice."""
    return wio.run(["next"]).stdout, wio.run(["next", "aaa111"]).stdout


def _both_json(wio: Wio) -> tuple[list[dict[str, object]], dict[str, object]]:
    """Get structured aggregate and targeted advice."""
    listed = wio.run(["next", "--json"])
    targeted = wio.run(["next", "aaa111", "--json"])
    assert listed.exit_code == targeted.exit_code == 0, (listed.stderr, targeted.stderr)
    return json.loads(listed.stdout), json.loads(targeted.stdout)


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_action_guidance_config(wio: Wio) -> None:
    """AC-1: Config exposes optional strings including their line breaks."""
    # Given an action with configured guidance and an action without it
    wio.fixture("config/rich")
    config = (
        _CONFIG.split(b'prolog = "Use a delivery worktree."')[0]
        + _CONFIG[_CONFIG.index(b"[stages.write]") :]
    )
    wio.put(_CONFIG_PATH, config)

    # When config check and both JSON listings run
    checked = wio.run(["config", "check"])
    shown = json.loads(wio.run(["config", "show", "actions.define", "--json"]).stdout)
    listed = json.loads(wio.run(["config", "list", "--json"]).stdout)

    # Then full key paths expose configured values and omit the absent keys
    assert checked.exit_code == 0
    assert (
        shown["actions.define.prolog"]["value"]
        == "Use a worktree.\nSet up the environment."
    )
    assert shown["actions.define.epilog"]["value"] == "Open the contract PR."
    assert {key: listed[key] for key in shown} == shown
    assert "actions.deliver.prolog" not in listed
    assert "actions.deliver.epilog" not in listed


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
@pytest.mark.parametrize("key", ["prolog", "epilog"])
def test_action_guidance_requires_a_string(wio: Wio, key: str) -> None:
    """AC-1: An array in either guidance field is diagnosed at its key path."""
    # Given an array in an action's guidance field
    wio.fixture("config/rich")
    config = '[actions.define]\ndescription = "Define."\n'
    wio.put(_CONFIG_PATH, (config + f'{key} = ["Instruction."]\n').encode())

    # When config check runs
    result = wio.run(["config", "check"])

    # Then it fails and names the exact key
    assert result.exit_code == 1
    assert f"actions.define.{key}" in result.stdout + result.stderr


@pytest.mark.channels(Channel.CLI)
@pytest.mark.parametrize(
    ("review", "stage"), [(None, "write"), ("fresh", "review"), ("fail", "write")]
)
def test_ready_stages_show_the_action_prolog(
    wio: Wio, review: str | None, stage: str
) -> None:
    """AC-2: Prologs accompany initial, fresh-session, and retry stages."""
    # Given the chosen definition state
    _setup(wio)
    if review:
        _record(wio, "define", "write")
    if review == "fail":
        _record(wio, "define", "review", "fail")

    # When both forms of next render the ready stage
    outputs = _both_text(wio)

    # Then setup precedes its context command with both instruction lines
    for output in outputs:
        assert output.index(
            "Use a worktree.\n    Set up the environment."
        ) < output.index(f"wio context aaa111 define {stage}")
        assert ("session: fresh" in output) == (review == "fresh")


@pytest.mark.channels(Channel.CLI)
def test_ready_successor_shows_setup_and_both_handoffs(wio: Wio) -> None:
    """AC-3 and AC-4: An available handoff precedes the successor preview."""
    # Given a completed define action and one ready delivery stage
    _setup(wio)
    _finish_define(wio)

    # When both forms of next run in text and JSON modes
    outputs = _both_text(wio)
    listed, targeted = _both_json(wio)

    # Then setup and both handoffs appear in the required order
    assert listed == [targeted]
    assert targeted["prolog"] == "Use a delivery worktree."
    assert targeted["epilogs"] == [_DEFINE, _DELIVER]
    for output in outputs:
        assert output.index("Open the contract PR.") < output.index(
            "Open the delivery PR."
        )
        assert "after successful completion" in output


@pytest.mark.channels(Channel.CLI)
@pytest.mark.parametrize("successor_guidance", [True, False])
def test_completed_handoff_on_active_work(
    wio: Wio, *, successor_guidance: bool
) -> None:
    """AC-3 and AC-4: A successor's guidance is independent of the prior handoff."""
    # Given a completed definition and an unstarted successor with optional guidance
    config = _CONFIG
    if not successor_guidance:
        config = config.replace(b'prolog = "Use a delivery worktree."\n', b"").replace(
            b'epilog = "Open the delivery PR."\n', b""
        )
    _setup(wio, config)
    _finish_define(wio)

    # When the successor finishes
    before, ready = _both_json(wio)
    _record(wio, "deliver", "build")
    after, done = _both_json(wio)

    # Then the available handoff follows the most recent action
    assert before == [ready]
    assert ready["epilogs"] == (
        [_DEFINE, _DELIVER] if successor_guidance else [_DEFINE]
    )
    assert ("prolog" in ready) == successor_guidance
    assert done["status"] == "done"
    assert after == ([done] if successor_guidance else [])
    assert done.get("epilogs") == (
        [{**_DELIVER, "available": True}] if successor_guidance else None
    )
    if successor_guidance:
        for output in _both_text(wio):
            assert "status: done" in output
            assert "Open the delivery PR." in output


@pytest.mark.channels(Channel.CLI)
def test_blocked_successor_keeps_completed_handoff_visible(wio: Wio) -> None:
    """AC-3: Aggregate advice includes blocked Works with an available epilog."""
    # Given a defined Work whose delivery depends on an unfinished Work
    work = _WORK.replace(b'id = "aaa111"', b'id = "aaa111"\ndepends_on = ["bbb222"]')
    config = _CONFIG.replace(
        b'after = ["define"]', b'after = ["define", "@dependencies:deliver"]'
    )
    _setup(wio, config, work)
    wio.put(
        ".agents/wio/works/dependency/README.md", _WORK.replace(b"aaa111", b"bbb222")
    )
    _finish_define(wio)

    # When both forms of next run
    listed, targeted = _both_json(wio)
    outputs = _both_text(wio)

    # Then the blocked Work is visible with its available handoff and no setup
    assert targeted in listed
    assert targeted["status"] == "blocked"
    assert targeted["epilogs"] == [_DEFINE]
    assert "prolog" not in targeted
    for output in outputs:
        assert "status: blocked" in output
        assert "Open the contract PR." in output


@pytest.mark.channels(Channel.CLI)
def test_available_handoff_follows_effective_records(wio: Wio) -> None:
    """AC-3: A started successor supersedes the handoff and a revert reopens a gate."""
    # Given a completed definition and a two-stage delivery
    _setup(
        wio, _CONFIG.replace(b'deliver = ["build"]', b'deliver = ["build", "verify"]')
    )
    _finish_define(wio)
    definition_pass = wio.driver.git(["rev-parse", "HEAD"]).stdout.strip()
    _record(wio, "deliver", "obsolete")
    _, obsolete = _both_json(wio)
    _record(wio, "deliver", "build")

    # When next runs before and after the definition pass is reverted
    started, delivery = _both_json(wio)
    wio.commit(
        f"Revert definition review\n\nThis reverts commit {definition_pass}.",
        empty=True,
    )
    reopened, definition = _both_json(wio)

    # Then the prior handoff disappears and the reopened gate previews definition
    assert obsolete["epilogs"] == [_DEFINE]
    assert started == [delivery]
    assert delivery["epilogs"] == [_DELIVER]
    assert reopened == [definition]
    assert definition["stage"] == "review"
    assert definition["epilogs"] == [{**_DEFINE, "available": False}]


@pytest.mark.channels(Channel.CLI)
def test_guidance_edits_only_change_advice(wio: Wio, sandbox: Sandbox) -> None:
    """AC-5: Guidance changes no readiness, records, working files, or event log."""
    # Given the ready final definition gate with an advice snapshot
    _setup(wio)
    _record(wio, "define", "write")
    _, before = _both_json(wio)
    wio.put(
        _CONFIG_PATH, _CONFIG.replace(b"Open the contract PR.", b"Send the contract.")
    )
    fingerprint = wio.fingerprint(".")

    # When advice is rendered twice
    first = _both_json(wio)
    second = _both_json(wio)

    # Then only instruction text changed and read-only commands wrote nothing
    assert first == second
    expected = {
        **before,
        "epilogs": [
            {**_DEFINE, "instruction": "Send the contract.", "available": False}
        ],
    }
    assert first == ([expected], expected)
    assert wio.fingerprint(".") == fingerprint
    assert not Path(sandbox.env["WIO_HOME"]).exists()


@pytest.mark.channels(Channel.CLI)
def test_absent_guidance_preserves_legacy_format(wio: Wio) -> None:
    """AC-4: A Work without guidance retains the original text and JSON advice."""
    # Given an action with neither instruction and no records
    config = b"""\
[works.defaults.actions]
deliver = ["build"]
[actions.deliver]
description = "Deliver"
[stages.build]
goal = "Build the deliverable."
"""
    _setup(wio, config)

    # When both forms render the ready stage
    outputs = _both_text(wio)
    listed, targeted = _both_json(wio)

    # Then the complete advice has the same fields and lines as before guidance
    assert listed == [targeted]
    assert targeted == {
        "work_id": "aaa111",
        "title": "Sample Work",
        "status": "ready",
        "action": "deliver",
        "stage": "build",
        "gate": False,
        "session": "any",
        "judge": None,
        "reason": "Stage `build` not yet recorded.",
        "blocked_by": [],
        "command": "wio context aaa111 deliver build",
        "follow_up": "Run `wio next aaa111` once this stage is committed.",
    }
    assert (
        outputs[0]
        == outputs[1]
        == (
            "aaa111  Sample Work\n"
            "  stage: deliver / build\n"
            "  reason: Stage `build` not yet recorded.\n"
            "  command: wio context aaa111 deliver build\n"
            "  follow-up: Run `wio next aaa111` once this stage is committed.\n"
        )
    )


@pytest.mark.channels(Channel.CLI)
def test_invalidated_run_drops_available_handoff(wio: Wio) -> None:
    """AC-3: Invalidation makes a completed run stale, leaving only its preview."""
    # Given a delivery invalidated by an on-demand action with no handoff
    config = (
        _CONFIG.replace(
            b"[actions.deliver]\n", b'[actions.deliver]\ninvalidated_by = ["amend"]\n'
        )
        + b'\n[actions.amend]\ndescription = "Amend"\non_demand = true\n'
    )
    work = _WORK.replace(b"-->\n", b'[actions]\namend = ["write"]\n-->\n')
    _setup(wio, config, work)
    _finish_define(wio)
    _record(wio, "deliver", "build")

    # When amending the definition invalidates the completed delivery
    _record(wio, "amend", "write")
    listed, targeted = _both_json(wio)

    # Then delivery awaits its first stage and only its preview is visible
    assert listed == [targeted]
    assert targeted["stage"] == "build"
    assert targeted["epilogs"] == [_DELIVER]


def _setup_delivery_review(wio: Wio, preset: str) -> tuple[str, str]:
    """Reach the final agent review with the repository's delivery guidance."""
    path = Path(__file__).resolve().parents[3] / _CONFIG_PATH
    source = tomllib.loads(path.read_text(encoding="utf-8"))
    pipeline = source["stage_presets"][preset]
    action = {
        key: source["actions"]["deliver"][key]
        for key in ("description", "prolog", "epilog")
    }
    stages = {name: _stage_fixture(source["stages"][name]) for name in pipeline}
    config = {
        "actions": {"deliver": action},
        "stages": stages,
        "works": {"defaults": {"actions": {"deliver": pipeline}}},
    }
    _setup(wio, tomli_w.dumps(config).encode())
    final_review, redo_stage = pipeline[-2], pipeline[-3]
    for name in pipeline[: pipeline.index(final_review)]:
        result = "pass" if stages[name].get("gate") else ""
        _record(wio, "deliver", name, result)
    return final_review, redo_stage


def _stage_fixture(stage: dict[str, object]) -> dict[str, object]:
    """Retain the stage fields that do not refer to external rules or roots."""
    return {
        key: value
        for key, value in stage.items()
        if key in {"gate", "goal", "judge", "session"}
    }


@pytest.mark.channels(Channel.CLI)
@pytest.mark.parametrize("preset", ["typed-boundary", "direct", "minimal", "integrate"])
@pytest.mark.parametrize("auto", [True, False])
def test_retirement_follows_delivery_completion(
    wio: Wio, sandbox: Sandbox, preset: str, *, auto: bool
) -> None:
    """AC-7: Handoff is previewed before retirement in either confirmation mode."""
    # Given the repository's delivery pipeline awaiting its final agent review
    final_review, _ = _setup_delivery_review(wio, preset)
    if auto:
        sandbox.env["WIO_AUTO"] = "1"

    # When a successful delivery reaches its completion commit
    _, review = _both_json(wio)
    if not auto:
        _record(wio, "deliver", final_review, "pass")
        assert (sandbox.root / _WORK_PATH).is_file()
    listed, final = _both_json(wio)
    completion = final_review if auto else "confirm"
    (sandbox.root / _WORK_PATH).unlink()
    _record(wio, "deliver", completion, "pass")
    retired = json.loads(wio.run(["next", "--json"]).stdout)

    # Then the final stage has a preview, and retired Works disappear
    assert ("epilogs" in review) == auto
    assert listed == [final]
    assert final["stage"] == completion
    assert final["epilogs"] == [
        {**_DELIVER, "instruction": "Open or update the delivery PR."}
    ]
    assert retired == []
    unknown = wio.run(["next", "aaa111"])
    assert unknown.exit_code == 2
    assert "Unknown Work" in unknown.stderr


@pytest.mark.channels(Channel.CLI)
@pytest.mark.parametrize("preset", ["typed-boundary", "direct", "minimal", "integrate"])
def test_failed_final_review_retains_contract_and_drops_preview(
    wio: Wio, sandbox: Sandbox, preset: str
) -> None:
    """AC-7: A failed final review under auto mode keeps the Work and reopens work."""
    # Given a final review that would complete delivery with auto mode enabled
    final_review, redo_stage = _setup_delivery_review(wio, preset)
    sandbox.env["WIO_AUTO"] = "1"

    # When review fails
    _, preview = _both_json(wio)
    _record(wio, "deliver", final_review, "fail")
    listed, redo = _both_json(wio)

    # Then the contract is retained and next proposes redoing the prior stage
    assert preview["epilogs"] == [
        {**_DELIVER, "instruction": "Open or update the delivery PR."}
    ]
    assert listed == [redo]
    assert redo["stage"] == redo_stage
    assert "epilogs" not in redo
    assert (sandbox.root / _WORK_PATH).is_file()
