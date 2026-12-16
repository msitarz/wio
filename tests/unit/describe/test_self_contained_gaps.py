# SPDX-License-Identifier: Apache-2.0
"""Unit drift tests for AC-4 lifecycle, schema, and output shape definitions."""

import argparse
import dataclasses
import json

from wio.contracts.location import ID_ALPHABET, ID_LENGTH
from wio.describe import (
    DescribeSpec,
    describe_command,
    render_command_json,
    render_command_text,
)
from wio.describe.delivery import DEFAULT_SIZE_THRESHOLD
from wio.next.render import render_step, render_steps
from wio.next.state import ActionEpilog, CompletionBlocker, NextStep


def _command_corpus(name: str) -> tuple[str, str, str]:
    """Return `(model_corpus, text, unescaped_json)` for one command."""
    desc = describe_command(name)
    rows = (
        f"{entry.key} {entry.value} {entry.description}"
        for table in desc.references
        for entry in table.entries
    )
    model_corpus = " ".join((*desc.invariants, *rows))
    text = render_command_text(desc)
    rendered_json = (
        render_command_json(desc).replace('\\"', '"').replace("\\u003c", "<")
    )
    return model_corpus, text, rendered_json


def _assert_terms_in_all_forms(name: str, terms: tuple[str, ...]) -> None:
    """Assert every required term appears in model, text, and JSON forms."""
    model_corpus, text, rendered_json = _command_corpus(name)
    for term in terms:
        assert term in model_corpus, (name, "model", term)
        assert term in text, (name, "text", term)
        assert term in rendered_json, (name, "json", term)


def test_contracts_description_matches_live_work_id_constants() -> None:
    """AC-4: `contracts` defines 6-char `ID_ALPHABET` id and collision check."""
    # Given live ID_ALPHABET and ID_LENGTH constants from wio.contracts.location
    assert len(ID_ALPHABET) == 32
    assert ID_LENGTH == 6
    expected = (ID_ALPHABET, str(ID_LENGTH), "collision")

    # When contracts description is inspected in model, text, and JSON
    # Then it states the 6-character ID_ALPHABET format and collision-checked generation
    _assert_terms_in_all_forms("contracts", expected)


def test_config_and_next_descriptions_define_scheduling_staleness_and_presets() -> None:
    """AC-4: `config` and `next` define `after`, `invalidated_by`, and presets."""
    # Given the live config and next descriptors and required terms
    terms = (
        "after",
        "invalidated_by",
        "@dependencies:<action>",
        "stage_presets",
        "works.defaults.actions",
    )

    # When inspected in model, text, and JSON
    # Then after, invalidated_by, @dependencies:<action>, stage_presets vs
    # works.defaults.actions, and bundle.size_threshold are defined
    _assert_terms_in_all_forms(
        "config",
        (
            *terms,
            "bundle.size_threshold",
            "bundle.harnesses.<name>.size_threshold",
            "unknown names fail wio config check",
        ),
    )
    _assert_terms_in_all_forms("next", terms)


def test_trailers_and_contracts_define_wio_items_and_section_patterns() -> None:
    """AC-4: `trailers` and `contracts` define `Wio-Items` tied to `pattern=` ids."""
    # Given the live trailers and contracts descriptors
    # When inspected in model, text, and JSON
    # Then Wio-Items is tied to section pattern= item ids
    _assert_terms_in_all_forms("trailers", ("Wio-Items", "pattern="))
    _assert_terms_in_all_forms("contracts", ("Wio-Items", "pattern="))


def test_next_description_matches_live_next_step_json_and_text_fields() -> None:
    """AC-4: `next` documents `wio next` text fields and `--json` `NextStep` keys."""
    # Given the live NextStep dataclass and rendered JSON/text shapes
    next_step_fields = {f.name for f in dataclasses.fields(NextStep)}
    sample = NextStep(
        work_id="aaa111",
        title="Sample",
        status="ready",
        action="deliver",
        stage="implement",
        gate=False,
        session="any",
        judge=None,
        reason="Stage `implement` not yet recorded.",
        blocked_by=(),
        prolog="Prepare worktree.",
        epilogs=(ActionEpilog("deliver", "Open PR.", available=False),),
        completion_blockers=(
            CompletionBlocker("bbb222", "deliver", "refs/heads/main", "awaiting_ref"),
        ),
        next_metadata="model=flash",
    )
    live_json_keys = tuple(json.loads(render_step(sample, as_json=True)).keys())
    empty_text = render_steps((), as_json=False).strip()
    text_labels = (
        empty_text,
        "stage:",
        "reason:",
        "next metadata:",
        "command:",
        "follow-up:",
        "status: blocked",
        "blocked by:",
        "awaiting ref:",
        "status: done",
        "epilog (",
    )

    # When next description is inspected in model, text, and JSON
    # Then text fields and NextStep JSON keys match live wio.next.state / render
    assert next_step_fields <= set(live_json_keys)
    _assert_terms_in_all_forms("next", (*live_json_keys, *text_labels))


def test_describe_description_matches_live_spec_and_threshold_defaults() -> None:
    """AC-4: `describe` documents threshold, `--example`, `--output`, `--inline`."""
    # Given DescribeSpec and DEFAULT_SIZE_THRESHOLD
    parser = argparse.ArgumentParser()
    DescribeSpec().configure(parser)
    option_flags = tuple(
        sorted(
            flag
            for action in parser._actions  # noqa: SLF001
            for flag in action.option_strings
            if flag not in {"-h", "--help"}
        )
    )
    terms = (
        *option_flags,
        str(DEFAULT_SIZE_THRESHOLD),
        "bundle.size_threshold",
        "bundle.harnesses.<name>.size_threshold",
    )

    # When describe description is inspected in model, text, and JSON
    # Then its threshold, --example, --output, and --inline rules match live code
    _assert_terms_in_all_forms("describe", terms)
