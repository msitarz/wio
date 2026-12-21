# SPDX-License-Identifier: Apache-2.0
"""Tests of the renderer of diagnostics."""

import json

from wio.formats import render_check, render_json, render_text
from wio.models.diagnostics import Diagnostic

LIST = [
    Diagnostic("error", "stages.x", "unknown stage"),
    Diagnostic("note", "a", "reserved"),
]


def test_text_and_json_follow_the_order_of_the_diagnostics() -> None:
    """Both renderers print the sorted list (AC-4)."""
    # Given an error at `stages.x` and a note at `a`

    # When both renderers run on it
    text = render_text(LIST)
    data = json.loads(render_json(LIST))

    # Then the text is the two lines in order and the JSON is an array of two
    # objects with `severity`, `where` and `message`, in the same order
    assert text == "note: a: reserved\nerror: stages.x: unknown stage"
    assert data == [
        {"severity": "note", "where": "a", "message": "reserved"},
        {"severity": "error", "where": "stages.x", "message": "unknown stage"},
    ]


def test_no_diagnostics_render_empty() -> None:
    """An empty list renders as nothing (AC-4)."""
    # Given an empty list
    empty: list[Diagnostic] = []

    # When both renderers run on it
    text = render_text(empty)
    rendered = render_json(empty)

    # Then the text is empty and the JSON is `[]`
    assert text == ""
    assert rendered == "[]"


def test_renderers_sort_lines_numerically() -> None:
    """Both renderers sort line numbers numerically via `sort_diagnostics`."""
    # Given a place on line 12 before one on line 4
    given = [
        Diagnostic("error", "t.md:12", "second"),
        Diagnostic("error", "t.md:4", "first"),
    ]

    # When both renderers run on it
    text = render_text(given)
    data = json.loads(render_json(given))

    # Then line 4 precedes line 12 in both text and JSON
    assert text == "error: t.md:4: first\nerror: t.md:12: second"
    assert [item["message"] for item in data] == ["first", "second"]


def test_a_check_with_nothing_to_report_prints_the_sentence_it_is_given() -> None:
    """AC-8: text and JSON for no diagnostic."""
    # Given no diagnostic
    sentence = "The contracts pass."

    # When `render_check` runs with `passes="The contracts pass."`, in text and as
    # JSON
    text = render_check([], as_json=False, passes=sentence)
    as_json = render_check([], as_json=True, passes=sentence)

    # Then the renderings are `The contracts pass.` and `[]`, each ending in a
    # newline
    assert (text, as_json) == ("The contracts pass.\n", "[]\n")


def test_render_check_appends_footer_only_in_non_empty_text_output() -> None:
    """`footer` is appended after diagnostics in text mode only."""
    # Given diagnostics, an empty list, and a footer hint
    hint = "Run `wio describe config`."

    # When `render_check` runs on non-empty and empty inputs in text and JSON modes
    text = render_check(LIST, as_json=False, passes="ok", footer=hint)
    as_json = render_check(LIST, as_json=True, passes="ok", footer=hint)
    clean = render_check([], as_json=False, passes="ok", footer=hint)

    # Then only non-empty text output includes the footer line
    assert text == f"note: a: reserved\nerror: stages.x: unknown stage\n{hint}\n"
    assert json.loads(as_json) == [
        {"severity": "note", "where": "a", "message": "reserved"},
        {"severity": "error", "where": "stages.x", "message": "unknown stage"},
    ]
    assert clean == "ok\n"
