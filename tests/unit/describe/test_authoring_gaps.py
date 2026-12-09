# SPDX-License-Identifier: Apache-2.0
"""Stubs for the `wio describe` authoring and reference gaps (Work ft53c8).

Each case states one acceptance-criterion bullet of the contract as a phrase the
description must contain, checked on the model and on both rendered forms (text
and `--json`). The exact wording is provisional until `describe-review`; the
implementation stage enables the stubs and may adjust phrases while keeping each
bullet covered. Preservation of existing `ReferenceEntry.value` tokens, `Config`
field descriptions and `KEYS` order is covered by the existing schema reference,
config listing and describe sync tests.
"""

import re

import pytest

from wio.describe import describe_command, describe_engine
from wio.describe.render import (
    render_command_json,
    render_command_text,
    render_engine_json,
    render_engine_text,
)

STUB = pytest.mark.skip(reason="stub: enabled by the ft53c8 implementation stage")

CONFIG = "config"
CONTRACTS = "contracts"
TEMPLATES = "templates"
RULES = "rules"
TRAILERS = "trailers"

# One (command, phrase) pair per acceptance-criterion bullet.
PHRASES: tuple[tuple[str, str], ...] = (
    # AC-2: stage continuity, action references, hierarchy, root reachability.
    (CONFIG, "continuable = false"),
    (CONFIG, "do not continue it"),
    (CONFIG, 'even when session = "any"'),
    (CONFIG, 'distinct from session = "fresh"'),
    (CONFIG, "after orders proposals"),
    (CONFIG, "refuses unknown @ scopes"),
    (CONFIG, "same-Work on_demand action whose completion_ref is unset"),
    (CONFIG, "@dependencies:<action>"),
    (CONFIG, "@descendants:<action>"),
    (CONFIG, "invalidated_by implies no order"),
    (CONFIG, "non-blocking note"),
    (CONFIG, "plain action names"),
    (CONFIG, "nesting derives parent-child relationships from subdirectories"),
    (CONFIG, "section inheritance"),
    (CONFIG, "flat treats every Work as a leaf"),
    (CONFIG, "reached by a selected root's rule_presets"),
    (CONFIG, "root_independent = true"),
    (CONFIG, "wio rules check errors"),
    # AC-3: contract metadata keys, roots, sections, --keep.
    (CONTRACTS, "tracks accepts any value and is ignored by wio contracts check"),
    (CONTRACTS, "[x] is an exempt non-wio TOML table"),
    (CONTRACTS, "[actions] maps action names to a stage preset name"),
    (CONTRACTS, 'roots = ["@descendants"] unions the descendants\' roots'),
    (CONTRACTS, "inherit sections resolve against ancestor contracts"),
    (CONTRACTS, "--keep <key> carries the key from the existing Work"),
    (CONTRACTS, "--keep refuses id, template, depends_on, and wio (exit 2)"),
    # AC-4: template tables and kind resolution.
    (TEMPLATES, "[contract] holds default contract metadata keys"),
    (TEMPLATES, "ignores id and template"),
    (TEMPLATES, "[actions] maps action names to a stage preset name"),
    (TEMPLATES, "wio contracts new [<kind>]"),
    (TEMPLATES, "[templates.kinds.<kind>] when --template is omitted"),
    # AC-5: rule discovery, naming, and root binding.
    (RULES, "rule files may sit anywhere inside .agents/wio/rules/<ruleset>/"),
    (RULES, "ruleset.toml sits at the ruleset root"),
    (RULES, "wio rules new creates <CODE>-<name>.md"),
    (RULES, "rules_always_include"),
    (RULES, "rules_always_exclude"),
    (RULES, "reached by a selected root's rule_presets"),
    (RULES, "root_independent = true"),
    (RULES, "wio rules check errors"),
    # AC-6: Wio-Work, fold, and check boundaries.
    (TRAILERS, "wio trailers <work> accepts one Work id"),
    (TRAILERS, "refuses comma-separated"),
    (TRAILERS, "Wio-Work: id1, id2"),
    (TRAILERS, "fold block <range> prints"),
    (TRAILERS, "fold body <range> reads a pull request body on stdin"),
    (TRAILERS, "appends the folded block"),
    (TRAILERS, "check --require fails on missing records"),
    (TRAILERS, "plain check warns on unknown config names"),
)


def _flat(text: str) -> str:
    """Collapse whitespace so wrapped phrases compare equal."""
    return re.sub(r"\s+", " ", text)


def _unescape(rendered_json: str) -> str:
    """Undo JSON string escapes that the phrases write literally."""
    return rendered_json.replace('\\"', '"').replace("\\u003c", "<")


def _model_text(name: str) -> str:
    """Join a command's invariants and reference rows into one text."""
    command = describe_command(name)
    rows = (
        f"{entry.key} {entry.value} {entry.description}"
        for table in command.references
        for entry in table.entries
    )
    return _flat(" ".join((*command.invariants, *rows)))


@STUB
@pytest.mark.parametrize(("name", "phrase"), PHRASES)
def test_command_reference_states_phrase(name: str, phrase: str) -> None:
    """AC-2..AC-6: each bullet's semantics appear in the command description."""
    # Given a command and a phrase its criterion requires
    # When the command's invariants and reference rows are read
    text = _model_text(name)

    # Then the phrase is stated
    assert phrase in text


@STUB
@pytest.mark.parametrize("name", [CONFIG, CONTRACTS, TEMPLATES, RULES, TRAILERS])
def test_command_phrases_survive_both_renderings(name: str) -> None:
    """AC-2..AC-6: text and `--json` carry every phrase the model carries."""
    # Given a command's required phrases
    command = describe_command(name)
    phrases = [phrase for owner, phrase in PHRASES if owner == name]

    # When the command is rendered as text and as JSON
    as_text = _flat(render_command_text(command))
    as_json = _flat(_unescape(render_command_json(command)))

    # Then both renderings carry every phrase
    assert all(phrase in as_text for phrase in phrases)
    assert all(phrase in as_json for phrase in phrases)


@STUB
def test_overview_directs_to_command_forms_and_env_controls() -> None:
    """AC-1: the overview names `wio describe <command> [--json]` and `WIO_*`."""
    # Given the engine overview in model, text, and JSON forms
    engine = describe_engine()
    forms = (
        _flat(" ".join(step.summary for step in engine.workflow)),
        _flat(render_engine_text(engine)),
        _flat(_unescape(render_engine_json(engine))),
    )

    # When each form is read
    # Then it directs readers to per-command forms and the environment controls,
    # either summarized or by pointing to `wio describe config`
    for form in forms:
        assert "wio describe <command> [--json]" in form
        assert "WIO_*" in form
        assert "wio describe config" in form or all(
            name in form
            for name in ("WIO_AUTO", "WIO_HOME", "WIO_LOG", "WIO_PREFER_HARNESS")
        )


@STUB
def test_overview_keeps_existing_workflow_guidance() -> None:
    """AC-1: the existing workflow steps and `WIO_HOME`/`WIO_AUTO` details stay."""
    # Given the engine overview's workflow steps
    steps = {step.name: step.summary for step in describe_engine().workflow}

    # When the existing guidance is looked up
    # Then the steps and the environment details remain
    assert {"Bootstrap", "Runtime loop", "State boundaries", "Gates and reviews"} <= (
        steps.keys()
    )
    assert "$WIO_HOME/log/" in steps["State boundaries"]
    assert "WIO_AUTO" in steps["Gates and reviews"]
