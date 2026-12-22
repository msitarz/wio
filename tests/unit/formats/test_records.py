# SPDX-License-Identifier: Apache-2.0
"""Tests of the reader and the shape check of records in `wio.formats`.

Each test is one criterion of the Work that builds them.
"""

from typing import Literal

import pytest

from wio.formats import check_shape, read

R = "Wio-Work: k3m9xq\nWio-Action: deliver\nWio-Stage: architecture"


def _kinds(message: str) -> list[tuple[str, str | None]]:
    """List the kind and key of each finding of a message read by `scan`.

    Args:
        message: The commit message.

    Returns:
        A pair for each finding, in order.
    """
    return [(f.kind, f.key) for f in check_shape(message, "scan")]


@pytest.mark.parametrize(
    "message",
    [
        R,
        f"{R}\nWio-Items: AC-1, AC-3\nWio-Result: pass\nWio-Judge: human",
        "Wio-Work: none",
        R.replace("k3m9xq", "k3m9xq, a7b2c4"),
        R.replace("k3m9xq", "PROJ-12"),
        "feat: x\n\nno record here",
        "feat: x\n\n```\n" + R + "\n```",
    ],
    ids=["R", "full", "none", "list", "A-1", "no-record", "fenced"],
)
def test_a_valid_message_has_no_finding(message: str) -> None:
    """AC-1: valid records of every form, no record and a fenced example."""
    # Given a valid message
    # When `check_shape` reads it with the `scan` reader
    findings = check_shape(message, "scan")

    # Then it returns no finding
    assert findings == []


@pytest.mark.parametrize(
    "message",
    [
        R.replace("k3m9xq", "k3 m9xq"),
        R.replace("k3m9xq", "none, k3m9xq"),
        R.replace("k3m9xq", "k3m9xq, k3m9xq"),
        "Wio-Action: deliver\nWio-Stage: architecture",
    ],
    ids=["space", "none-in-list", "repeated", "no-work"],
)
def test_the_work_value_is_judged(message: str) -> None:
    """AC-2: an invalid id, an invalid list and a record with no Work."""
    # Given a record whose `Wio-Work` is wrong
    # When `check_shape` reads it
    findings = check_shape(message, "scan")

    # Then it returns one `malformed` finding with the key `Wio-Work` and the
    # first line, which holds the value or opens the record
    assert [(f.kind, f.key, f.number) for f in findings] == [
        ("malformed", "Wio-Work", 1)
    ]


@pytest.mark.parametrize(
    ("message", "key"),
    [
        (R.replace("\nWio-Stage: architecture", ""), "Wio-Stage"),
        ("Wio-Work: none\nWio-Stage: architecture", "Wio-Stage"),
        (f"{R}\nWio-Stage: wiring", "Wio-Stage"),
        (f"{R}\nWio-Judge: human", "Wio-Judge"),
    ],
    ids=["missing", "forbidden", "repeated", "judge-without-result"],
)
def test_the_other_keys_are_judged(message: str, key: str) -> None:
    """AC-3: a missing, forbidden or repeated key and a lone judge."""
    # Given a record with a fault in a key other than `Wio-Work`
    # When `check_shape` reads it
    kinds = _kinds(message)

    # Then it returns one `malformed` finding with that key
    assert kinds == [("malformed", key)]


def test_a_repeated_key_is_found_at_its_second_line() -> None:
    """AC-3: the finding names the line of the second `Wio-Stage`."""
    # Given R with a second `Wio-Stage: wiring` line, the fourth of the message
    message = f"{R}\nWio-Stage: wiring"

    # When `check_shape` reads it with the `scan` reader
    findings = check_shape(message, "scan")

    # Then it returns one `malformed` finding with the key `Wio-Stage` and line 4
    assert [(f.kind, f.key, f.number) for f in findings] == [
        ("malformed", "Wio-Stage", 4)
    ]


@pytest.mark.parametrize(
    ("message", "key"),
    [
        (R.replace("architecture", "Bad Stage"), "Wio-Stage"),
        (R.replace("deliver", "Deliver"), "Wio-Action"),
        (f"{R}\nWio-Result: Pass", "Wio-Result"),
        (f"{R}\nWio-Result: pass\nWio-Judge: robot", "Wio-Judge"),
        (f"{R}\nWio-Items: AC-1,AC-3", "Wio-Items"),
    ],
    ids=["stage", "action", "result", "judge", "items"],
)
def test_a_value_of_the_wrong_form_is_malformed(message: str, key: str) -> None:
    """AC-4: a name, a judge and items of the wrong form."""
    # Given a record with a value of the wrong form
    # When `check_shape` reads it with the `scan` reader
    kinds = _kinds(message)

    # Then it returns one `malformed` finding with that key
    assert kinds == [("malformed", key)]


@pytest.mark.parametrize(
    "message",
    [
        R.replace("architecture", "nosuch"),
        f"{R}\nWio-Result: maybe\nWio-Judge: agent",
    ],
    ids=["stage", "result"],
)
def test_a_name_the_config_may_not_list_is_not_judged(message: str) -> None:
    """AC-4: the modes check the config, so the shape check finds nothing."""
    # Given a record with a well-formed name or result the config may not list
    # When `check_shape` reads it with the `scan` reader
    findings = check_shape(message, "scan")

    # Then it returns no finding
    assert findings == []


def test_an_unknown_key_is_a_finding_of_its_own() -> None:
    """AC-5: `Wio-Criteria` is `unknown-key`, and a `none` record also breaks."""
    # Given R with a `Wio-Criteria` line, and `Wio-Work: none` with the same line
    line = "Wio-Criteria: AC-1"

    # When `check_shape` reads each with the `scan` reader
    plain = _kinds(f"{R}\n{line}")
    none = _kinds(f"Wio-Work: none\n{line}")

    # Then the first gives one `unknown-key` finding, and the second also a
    # `malformed` finding for the forbidden key
    assert plain == [("unknown-key", "Wio-Criteria")]
    assert sorted(none) == [
        ("malformed", "Wio-Criteria"),
        ("unknown-key", "Wio-Criteria"),
    ]


def test_a_line_in_a_paragraph_with_prose_is_invisible_under_scan() -> None:
    """AC-6: each `Wio-` line of a paragraph that also holds prose is found."""
    # Given a paragraph that holds R and the prose line `Fixes the login bug`
    message = f"{R}\nFixes the login bug"

    # When `check_shape` reads it with the `scan` reader
    kinds = _kinds(message)

    # Then it returns one `invisible` finding for each of the three `Wio-` lines
    assert [kind for kind, _ in kinds] == ["invisible"] * 3


def test_a_record_before_the_last_paragraph_is_invisible_under_git() -> None:
    """AC-6: R followed by another record is not seen, the last one is."""
    # Given R, a blank line, and a second record that git sees as the last
    last = R.replace("k3m9xq", "a7b2c4")
    message = f"{R}\n\n{last}"

    # When `check_shape` reads it with the `git` reader
    findings = check_shape(message, "git")

    # Then it returns one `invisible` finding for each `Wio-` line of R, and
    # none for the last paragraph
    assert [f.kind for f in findings] == ["invisible"] * 3
    assert [f.number for f in findings] == [1, 2, 3]


def test_findings_say_what_is_wrong_and_where() -> None:
    """AC-7: line numbers, non-empty messages and the order of the message."""
    # Given a subject, a body paragraph and R with bad items and an unknown key
    message = f"fix: x\n\nbody\n\n{R}\nWio-Items: AC-1,AC-3\nWio-Criteria: AC-1"

    # When `check_shape` reads it with the `scan` reader
    findings = check_shape(message, "scan")

    # Then the `malformed` finding comes before the `unknown-key` one, each with
    # its 1-based line number and a non-empty message
    assert [(f.kind, f.number) for f in findings] == [
        ("malformed", 8),
        ("unknown-key", 9),
    ]
    assert all(f.message for f in findings)


def test_the_scan_reader_decides_what_is_a_record() -> None:
    """AC-8: only the middle record is read, with no rejected line."""
    # Given R in the middle, another in a fenced block and a `# Wio-Work` line
    other = R.replace("k3m9xq", "a7b2c4")
    message = f"feat: x\n\n{R}\n\n```\n{other}\n```\n\n# Wio-Work: zzzzzz"

    # When `read` reads it with the `scan` reader
    reading = read(message, "scan")

    # Then the `Reading` holds R alone with line numbers and no rejected line
    assert len(reading.records) == 1
    assert [t.number for t in reading.records[0].trailers] == [3, 4, 5]
    assert reading.rejected == ()


def test_the_git_reader_decides_what_is_a_record() -> None:
    """AC-8: R before a `Co-authored-by` paragraph is rejected, not read."""
    # Given R, a blank line and a `Co-authored-by` paragraph
    message = f"{R}\n\nCo-authored-by: A <a@example.com>"

    # When `read` reads it with the `git` reader
    reading = read(message, "git")

    # Then the `Reading` holds no record and the three `Wio-` lines of R as
    # rejected lines
    assert reading.records == ()
    assert [t.number for t in reading.rejected] == [1, 2, 3]


def test_a_comment_line_is_left_out_under_scan_and_not_under_git() -> None:
    """A `#` line does not break a record under `scan`."""
    # Given R with a `#` comment line inside its paragraph
    message = f"{R}\n# a comment"

    # When `check_shape` reads it with the `scan` reader
    findings = check_shape(message, "scan")

    # Then it returns no finding
    assert findings == []


def test_a_last_paragraph_with_prose_is_not_a_record_under_git() -> None:
    """The `git` reader rejects the `Wio-` lines of a last paragraph with prose."""
    # Given R followed by a prose line in the last paragraph
    message = f"feat: x\n\n{R}\nwrapped prose"

    # When `read` reads it with the `git` reader
    reading = read(message, "git")

    # Then it holds no record and the three `Wio-` lines as rejected
    assert reading.records == ()
    assert [t.number for t in reading.rejected] == [3, 4, 5]


def test_a_rejected_line_is_ordered_with_the_records() -> None:
    """Findings of records and of rejected lines come in the message's order."""
    # Given a rejected line before a record with a bad value
    message = f"Wio-Work: a7b2c4\nprose\n\n{R}\nWio-Items: AC-1,AC-3"

    # When `check_shape` reads it with the `scan` reader
    numbers = [f.number for f in check_shape(message, "scan")]

    # Then the numbers rise
    assert numbers == [1, 7]


@pytest.mark.parametrize("reader", ["scan", "git"])
def test_indented_continuations_unfold_under_scan_and_git(
    reader: Literal["scan", "git"],
) -> None:
    """AC-1: space- and tab-indented continuations unfold under both readers."""
    # Given a record with space-, tab-, and empty-opening indented continuations
    opening_work = "Wio-Work: a1b2c3,"
    opening_items = "Wio-Items:"
    message = (
        f"feat: wrap\n\n"
        f"{opening_work}\n\td4e5f6  \n"
        f"Wio-Action: deliver\n"
        f"Wio-Stage: implementation\n"
        f"{opening_items}\n  AC-1, AC-2,  \n  AC-3, AC-4"
    )

    # When `read` and `check_shape` parse the message
    reading = read(message, reader)
    findings = check_shape(message, reader)

    # Then continuations join cleanly, opening line metadata stays intact, and
    # no lines are rejected or reported
    assert reading.rejected == ()
    assert findings == []
    assert len(reading.records) == 1
    work, _, _, items = reading.records[0].trailers
    assert (work.value, work.number, work.text) == (
        "a1b2c3, d4e5f6",
        3,
        opening_work,
    )
    assert (items.value, items.number, items.text) == (
        "AC-1, AC-2, AC-3, AC-4",
        7,
        opening_items,
    )


@pytest.mark.parametrize("reader", ["scan", "git"])
def test_indented_continuation_on_non_wio_trailer_keeps_record(
    reader: Literal["scan", "git"],
) -> None:
    """AC-1: indented continuation on a non-`Wio-` trailer does not break parsing."""
    # Given a record paragraph containing a wrapped `Signed-off-by` trailer
    message = f"{R}\nSigned-off-by: Alice\n  <alice@example.com>"

    # When `read` and `check_shape` parse the message
    reading = read(message, reader)
    findings = check_shape(message, reader)

    # Then only the `Wio-` trailers appear in the record and nothing is flagged
    assert reading.rejected == ()
    assert findings == []
    assert len(reading.records) == 1
    assert [t.key for t in reading.records[0].trailers] == [
        "Wio-Work",
        "Wio-Action",
        "Wio-Stage",
    ]


@pytest.mark.parametrize("reader", ["scan", "git"])
def test_leading_indented_line_rejects_paragraph(
    reader: Literal["scan", "git"],
) -> None:
    """AC-1: a leading indented line with no preceding trailer rejects the block."""
    # Given a paragraph starting with an indented line followed by `Wio-` lines
    message = f"  leading text\n{R}"

    # When `read` and `check_shape` parse the message
    reading = read(message, reader)
    findings = check_shape(message, reader)

    # Then the paragraph is rejected and every `Wio-` line is invisible
    assert reading.records == ()
    assert [t.number for t in reading.rejected] == [2, 3, 4]
    assert [(f.kind, f.number) for f in findings] == [
        ("invisible", 2),
        ("invisible", 3),
        ("invisible", 4),
    ]


def test_comment_line_with_indented_continuation_scan_vs_git() -> None:
    """AC-1: `#` comments are ignored under `scan` and reject under `git`."""
    # Given a record with a `#` comment between a trailer and its continuation
    message = f"{R}\nWio-Items: AC-1,\n# comment\n  AC-2"

    # When `read` parses under `scan` and under `git`
    scan_reading = read(message, "scan")
    git_reading = read(message, "git")

    # Then `scan` unfolds cleanly while `git` rejects every `Wio-` line
    assert scan_reading.rejected == ()
    assert scan_reading.records[0].trailers[-1].value == "AC-1, AC-2"
    assert git_reading.records == ()
    assert [t.number for t in git_reading.rejected] == [1, 2, 3, 4]


def test_unindented_comma_continuations_unfold_under_scan() -> None:
    """AC-2: multi-line unindented comma wraps unfold cleanly under `scan`."""
    # Given a record with multi-line unindented comma-terminated `Wio-` trailers
    work_open = "Wio-Work: a1b2c3, b2c3d4,"
    items_open = "Wio-Items: AC-1, AC-2,"
    message = (
        f"{work_open}\nc3d4e5, d4e5f6,\ne5f6a7\n"
        "Wio-Action: deliver\n"
        "Wio-Stage: implementation\n"
        f"{items_open}\n  AC-3, AC-4,  \nAC-5"
    )

    # When `read` and `check_shape` parse under `scan`
    reading = read(message, "scan")
    findings = check_shape(message, "scan")

    # Then values unfold with single spaces and keep opening line metadata
    assert reading.rejected == ()
    assert findings == []
    work, _, _, items = reading.records[0].trailers
    assert (work.value, work.number, work.text) == (
        "a1b2c3, b2c3d4, c3d4e5, d4e5f6, e5f6a7",
        1,
        work_open,
    )
    assert (items.value, items.number, items.text) == (
        "AC-1, AC-2, AC-3, AC-4, AC-5",
        6,
        items_open,
    )


def test_unindented_comma_continuations_are_rejected_under_git() -> None:
    """AC-2: unindented comma wraps remain invisible under `git`."""
    # Given a record whose `Wio-Items` wraps at column 0 after a comma
    message = f"{R}\nWio-Items: AC-1, AC-2,\nAC-3, AC-4"

    # When `read` and `check_shape` parse under `git`
    reading = read(message, "git")
    findings = check_shape(message, "git")

    # Then no record is taken and every `Wio-` line is reported as invisible
    assert reading.records == ()
    assert [t.number for t in reading.rejected] == [1, 2, 3, 4]
    assert [f.kind for f in findings] == ["invisible"] * 4


def test_key_value_line_after_trailing_comma_starts_new_trailer() -> None:
    """AC-2: a `Key: value` line after a comma is not absorbed as a continuation."""
    # Given `Wio-Items: AC-1,` followed by `Wio-Stage: build`
    message = (
        "Wio-Work: k3m9xq\nWio-Action: deliver\nWio-Items: AC-1,\nWio-Stage: build"
    )

    # When `read` and `check_shape` parse under `scan`
    reading = read(message, "scan")
    findings = check_shape(message, "scan")

    # Then `Wio-Stage` is its own trailer and `Wio-Items` is malformed on line 3
    assert [t.key for t in reading.records[0].trailers] == [
        "Wio-Work",
        "Wio-Action",
        "Wio-Items",
        "Wio-Stage",
    ]
    assert [(f.kind, f.key, f.number) for f in findings] == [
        ("malformed", "Wio-Items", 3)
    ]


@pytest.mark.parametrize(
    ("message", "expected_numbers"),
    [
        (f"{R}\nFixes the login bug", [1, 2, 3]),
        (f"Signed-off-by: Alice,\nBob\n{R}", [3, 4, 5]),
    ],
    ids=["non-comma-wio", "comma-non-wio"],
)
def test_unindented_lines_not_absorbed_without_comma_wio(
    message: str,
    expected_numbers: list[int],
) -> None:
    """AC-2: non-comma `Wio-` and comma non-`Wio-` lines reject unindented prose."""
    # Given a paragraph where an unindented non-trailer line cannot continue
    # When `read` and `check_shape` parse under `scan`
    reading = read(message, "scan")
    findings = check_shape(message, "scan")

    # Then the paragraph is rejected and every `Wio-` line is invisible
    assert reading.records == ()
    assert [t.number for t in reading.rejected] == expected_numbers
    assert [f.kind for f in findings] == ["invisible"] * len(expected_numbers)


@pytest.mark.parametrize(
    ("message", "key", "line", "number"),
    [
        (
            "Wio-Work: a1b2c3,\na1b2c3\nWio-Action: deliver\nWio-Stage: build",
            "Wio-Work",
            "Wio-Work: a1b2c3,",
            1,
        ),
        (
            f"{R}\nWio-Items: AC-1,\nAC-2,AC-3",
            "Wio-Items",
            "Wio-Items: AC-1,",
            4,
        ),
        (
            f"{R}\nWio-Items: AC-1,\nAC 2",
            "Wio-Items",
            "Wio-Items: AC-1,",
            4,
        ),
    ],
    ids=["repeated-work", "missing-space", "space-in-item"],
)
def test_malformed_unfolded_value_reports_at_opening_line(
    message: str,
    key: str,
    line: str,
    number: int,
) -> None:
    """AC-2: malformed unfolded values report at the trailer's opening line."""
    # Given a wrapped `Wio-` trailer whose unfolded value breaks grammar
    # When `check_shape` parses under `scan`
    findings = check_shape(message, "scan")

    # Then one `malformed` finding points to the opening line and text
    assert [(f.kind, f.key, f.line, f.number) for f in findings] == [
        ("malformed", key, line, number)
    ]


@pytest.mark.skip(reason="Pending implementation of pagzxt.")
@pytest.mark.parametrize("reader", ["scan", "git"])
def test_valid_wio_pipeline_passes_shape_check_under_both_readers(
    reader: str,
) -> None:
    """AC-1: valid `Wio-Pipeline` passes `check_shape` under `scan` and `git`."""
    # Given a Work record with `Wio-Pipeline` immediately after `Wio-Action`
    message = (
        "Wio-Work: abc123\n"
        "Wio-Action: deliver\n"
        "Wio-Pipeline: build, review, confirm\n"
        "Wio-Stage: build"
    )

    # When `check_shape` checks the record under the configured reader
    findings = check_shape(message, "scan" if reader == "scan" else "git")

    # Then no findings are reported
    assert findings == []


@pytest.mark.skip(reason="Pending implementation of pagzxt.")
@pytest.mark.parametrize(
    "pipeline_line",
    [
        "Wio-Pipeline:",
        "Wio-Pipeline: build,review",
        "Wio-Pipeline: build,  review",
        "Wio-Pipeline: , build",
        "Wio-Pipeline: build,",
        "Wio-Pipeline: Build, review",
        "Wio-Pipeline: build, review, build",
    ],
    ids=[
        "empty",
        "no-space",
        "double-space",
        "leading-comma",
        "trailing-comma",
        "invalid-name",
        "duplicate-stage",
    ],
)
def test_malformed_wio_pipeline_is_rejected(pipeline_line: str) -> None:
    """AC-1: syntactically invalid `Wio-Pipeline` values produce `malformed`."""
    # Given a Work record with a malformed `Wio-Pipeline` value
    message = (
        f"Wio-Work: abc123\nWio-Action: deliver\n{pipeline_line}\nWio-Stage: build"
    )

    # When `check_shape` validates the record
    kinds = _kinds(message)

    # Then one `malformed` finding is emitted for `Wio-Pipeline`
    assert kinds == [("malformed", "Wio-Pipeline")]


@pytest.mark.skip(reason="Pending implementation of pagzxt.")
def test_wio_pipeline_is_forbidden_in_none_record() -> None:
    """AC-1: `Wio-Pipeline` in a `Wio-Work: none` record is `malformed`."""
    # Given a `Wio-Work: none` record carrying `Wio-Pipeline`
    message = "Wio-Work: none\nWio-Pipeline: build"

    # When `check_shape` validates the record
    kinds = _kinds(message)

    # Then `Wio-Pipeline` is rejected as `malformed`
    assert kinds == [("malformed", "Wio-Pipeline")]
