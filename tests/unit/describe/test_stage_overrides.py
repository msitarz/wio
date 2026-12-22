# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio describe` Stage schema and resolution parity (AC-6)."""

import re

import pytest

from wio.describe import (
    describe_command,
    describe_engine,
    render_command_json,
    render_command_text,
    render_engine_json,
    render_engine_text,
)


def _flat(text: str) -> str:
    """Collapse whitespace so wrapped lines compare equal."""
    return re.sub(r"\s+", " ", text)


def _unescape(rendered_json: str) -> str:
    """Undo JSON escapes so literal phrases compare uniformly."""
    return rendered_json.replace('\\"', '"').replace("\\u003c", "<")


def _command_forms(name: str) -> tuple[str, str, str]:
    """Return flattened `(model, text, unescaped_json)` forms for `name`."""
    desc = describe_command(name)
    rows = (
        f"{entry.key} {entry.value} {entry.description}"
        for table in desc.references
        for entry in table.entries
    )
    model = _flat(" ".join((*desc.invariants, *rows)))
    text = _flat(render_command_text(desc))
    rendered_json = _flat(_unescape(render_command_json(desc)))
    return model, text, rendered_json


def test_describe_drops_continuable_wording() -> None:
    """AC-6: engine and command descriptors drop `continuable` wording."""
    # Given the engine overview and config, next, and context command descriptors
    engine = describe_engine()
    forms = (
        _flat(render_engine_text(engine)),
        _flat(_unescape(render_engine_json(engine))),
        *_command_forms("config"),
        *_command_forms("next"),
        *_command_forms("context"),
    )

    # When checking rendered text, JSON, and model forms
    # Then no form mentions continuable or do not continue it
    assert all("continuable" not in form for form in forms)
    assert all("do not continue it" not in form for form in forms)


@pytest.mark.parametrize(
    ("command", "terms"),
    [
        (
            "config",
            (
                "next_metadata",
                "stages.<name>.harnesses.<name>",
                "top-level harnesses",
                'next_metadata = ""',
                "WIO_PREFER_HARNESS",
                "prefer_harness",
            ),
        ),
        (
            "next",
            (
                "next_metadata",
                "stages.<name>.harnesses.<name>",
                'next_metadata = ""',
                "WIO_PREFER_HARNESS",
                "prefer_harness",
                "without emitting a `harness` key",
            ),
        ),
        (
            "context",
            (
                "stages.<name>.harnesses.<name>",
                "next_metadata",
            ),
        ),
    ],
)
def test_describe_documents_stage_overrides_and_resolution(
    command: str, terms: tuple[str, ...]
) -> None:
    """AC-6: `config`, `next`, and `context` describe overrides and resolution."""
    # Given a command descriptor in model, text, and JSON forms
    forms = _command_forms(command)

    # When inspecting each form for the Stage schema and resolution rules
    # Then every required term appears across model, text, and JSON
    for term in terms:
        assert all(term in form for form in forms), (command, term)


def test_describe_drops_legacy_log_harness_keys() -> None:
    """AC-7: describe omits `log.harnesses` and `log.prefer_harness` everywhere."""
    # Given the engine overview and affected command descriptors
    engine = describe_engine()
    forms = (
        _flat(render_engine_text(engine)),
        _flat(_unescape(render_engine_json(engine))),
        *_command_forms("config"),
        *_command_forms("context"),
        *_command_forms("next"),
        *_command_forms("describe"),
        *_command_forms("log"),
    )

    # When checking rendered text, JSON, and model forms
    config_forms = _command_forms("config")

    # Then no legacy `[log]` harness key appears and promoted terms are present
    assert all("log.harnesses" not in form for form in forms)
    assert all("log.prefer_harness" not in form for form in forms)
    for term in (
        "harnesses.<name>",
        "prefer_harness",
        "built-in harnesses",
        "log.record_env_vars",
    ):
        assert all(term in form for form in config_forms), term
