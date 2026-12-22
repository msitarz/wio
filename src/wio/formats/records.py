# SPDX-License-Identifier: Apache-2.0
"""The reader and the shape check of the `Wio-*` records of a commit message.

Every `wio trailers` command reads records through `read` and judges their form
through `check_shape`, so no command has its own idea of either. Both read a
message as text and touch no file, git or config.
"""

import re
from itertools import groupby
from operator import attrgetter
from typing import TYPE_CHECKING

from wio.formats.rendering import KEYS
from wio.models.records import Finding, Reading, Record, Trailer

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Sequence

    from wio.models.config import Reader
    from wio.models.records import FindingKind

type _Block = list[tuple[int, str]]
"""A paragraph as its lines with their 1-based numbers in the message."""

_TRAILER = re.compile(r"(?P<key>[A-Za-z][A-Za-z0-9-]*):[ \t]*(?P<value>.*?)[ \t]*")
_FENCE = re.compile(r" {0,3}(```|~~~)")
_NAME = re.compile(r"[a-z0-9][a-z0-9-]*")
_KNOWN = frozenset(KEYS)
_NEEDS_WORK = ("Wio-Action", "Wio-Stage")


def read(message: str, reader: Reader) -> Reading:
    """Read the records of a message the way the configured reader does.

    The `scan` reader takes every paragraph made only of `Wio-` lines (and
    optional non-`Wio-` trailers), outside fenced code blocks and leaving out
    lines that start with `#`, unfolding RFC 822 indented continuations and
    unindented continuations after comma-terminated `Wio-` lines. The `git`
    reader takes only the trailers of the last paragraph, unfolding only
    indented continuations, as `git interpret-trailers` does. A `Wio-` line
    that the reader would take for a record but does not, such as one in a
    paragraph with prose, is kept as rejected. Under `scan`, a line in a fenced
    code block or starting with `#` is none of the reader's business and is not
    rejected.

    Args:
        message: The whole commit message, or a pull request body.
        reader: The reader the project configured.

    Returns:
        The records in the order of the message, and the rejected `Wio-` lines.
        It judges no form: a record with a wrong value is still a record.
    """
    if "Wio-" not in message:
        return Reading((), ())
    match reader:
        case "scan":
            return _paragraphs(message, last_only=False)
        case "git":
            return _paragraphs(message, last_only=True)


def check_shape(message: str, reader: Reader) -> list[Finding]:
    """Judge the form of every record of a message.

    A record is judged for its keys, the form of each value and the ids of each
    list, and not against the config or the Works, which the modes check. A key
    that is missing, repeated or forbidden in a `Wio-Work: none` record, a
    `Wio-Judge` with no `Wio-Result`, and a repeated id or a `none` in a list of
    Works are `malformed`; a `Wio-` key the engine does not define is
    `unknown-key`. A
    rejected `Wio-` line is an `invisible` finding.

    Args:
        message: The whole commit message, or a pull request body.
        reader: The reader the project configured.

    Returns:
        The findings in the order of the message; none for a valid message and
        none for a message with no record, which a mode requires or not.
    """
    reading = read(message, reader)
    findings = [f for record in reading.records for f in _judge_record(record)]
    rejected = map(_invisible, reading.rejected)
    return sorted([*findings, *rejected], key=attrgetter("number"))


def _paragraphs(message: str, *, last_only: bool) -> Reading:
    """Split a message into paragraphs and take its records from them."""
    blocks = _blocks(message, skip_quoted=not last_only)
    records: list[Record] = []
    rejected: list[Trailer] = []
    for index, block in enumerate(blocks):
        taken = not last_only or index == len(blocks) - 1
        record = (
            read_paragraph(block, unindented_comma=not last_only) if taken else None
        )
        if record is None:
            rejected.extend(_wio_lines(block))
        else:
            records.append(record)
    return Reading(tuple(records), tuple(rejected))


def _blocks(message: str, *, skip_quoted: bool) -> list[_Block]:
    """Cut a message into paragraphs at its blank lines."""
    kept = _kept(message, skip_quoted=skip_quoted)
    return [
        [line for line in g if line] for cut, g in groupby(kept, key=_is_cut) if not cut
    ]


def _is_cut(line: tuple[int, str] | None) -> bool:
    """Tell whether an entry of `_kept` ends a paragraph."""
    return line is None


def _kept(message: str, *, skip_quoted: bool) -> Iterator[tuple[int, str] | None]:
    """Walk the lines of a message, marking where paragraphs end."""
    fenced = False
    for number, text in enumerate(message.splitlines(), start=1):
        opens = (
            skip_quoted
            and ("```" in text or "~~~" in text)
            and _FENCE.match(text) is not None
        )
        fenced = fenced != opens
        if opens or not text.strip():
            yield None
        elif not _dropped(text, fenced=fenced, skip_quoted=skip_quoted):
            yield number, text


def _dropped(text: str, *, fenced: bool, skip_quoted: bool) -> bool:
    """Tell whether the `scan` reader leaves a line out."""
    return skip_quoted and (fenced or text.startswith("#"))


def _parse(number: int, text: str) -> Trailer | None:
    """Read a line as a `Key: value` trailer."""
    if ":" not in text:
        return None
    match = _TRAILER.fullmatch(text)
    if match is None:
        return None
    return Trailer(match["key"], match["value"], text, number)


def _wio_lines(block: _Block) -> tuple[Trailer, ...]:
    """Find the `Wio-` trailers among the lines of a paragraph."""
    parsed = (_parse(number, text) for number, text in block if text.startswith("Wio-"))
    return tuple(t for t in parsed if t is not None)


def read_paragraph(
    block: Sequence[tuple[int, str]],
    *,
    unindented_comma: bool = False,
) -> Record | None:
    """Parse one paragraph of `(line_number, text)` lines into a `Record`.

    Unfolds RFC 822 space- or tab-indented continuations for any preceding
    trailer, and when `unindented_comma` is true also unfolds unindented
    non-trailer lines after a `Wio-` trailer whose accumulated value ends with
    `,`. Continuation lines are stripped of leading and trailing spaces/tabs and
    joined with a single space (or directly when the opening value is empty);
    `Trailer.number` and `Trailer.text` remain the opening line's.

    Args:
        block: Non-blank lines of a paragraph as `(1-based number, raw text)`.
        unindented_comma: Whether unindented continuations after
            comma-terminated `Wio-` trailers are accepted.

    Returns:
        A `Record` of the paragraph's `Wio-` trailers when every line parses as
        a trailer or valid continuation and at least one `Wio-` trailer is
        present, or `None` otherwise.
    """
    parsed: list[Trailer] = []
    for number, text in block:
        if not _consume_line(parsed, number, text, unindented_comma=unindented_comma):
            return None
    wio = tuple(t for t in parsed if t.key.startswith("Wio-"))
    return Record(wio) if wio else None


def _consume_line(
    parsed: list[Trailer],
    number: int,
    text: str,
    *,
    unindented_comma: bool,
) -> bool:
    """Append a trailer or fold a continuation line into `parsed`."""
    if _is_indented(text):
        return _fold_if_open(parsed, text)
    trailer = _parse(number, text)
    if trailer is not None:
        parsed.append(trailer)
        return True
    return _fold_unindented(parsed, text, enabled=unindented_comma)


def _is_indented(text: str) -> bool:
    """Tell whether a line starts with an RFC 822 folding space or tab."""
    return text.startswith((" ", "\t"))


def _can_continue_unindented(trailer: Trailer) -> bool:
    """Tell whether an unindented non-trailer line may continue a trailer."""
    return trailer.key.startswith("Wio-") and trailer.value.endswith(",")


def _append_continuation(trailer: Trailer, text: str) -> Trailer:
    """Join a continuation line onto a trailer value with a single space."""
    part = text.strip(" \t")
    value = f"{trailer.value} {part}" if trailer.value else part
    return Trailer(trailer.key, value, trailer.text, trailer.number)


def _fold_if_open(parsed: list[Trailer], text: str) -> bool:
    """Fold a line onto the preceding trailer when one is open."""
    if not parsed:
        return False
    parsed[-1] = _append_continuation(parsed[-1], text)
    return True


def _fold_unindented(parsed: list[Trailer], text: str, *, enabled: bool) -> bool:
    """Fold an unindented line onto an open comma-terminated `Wio-` trailer."""
    if not enabled or not parsed or not _can_continue_unindented(parsed[-1]):
        return False
    parsed[-1] = _append_continuation(parsed[-1], text)
    return True


def _judge_record(record: Record) -> list[Finding]:
    """Judge the keys and the values of one record."""
    unique, findings = _first_of_each(record.trailers)
    findings += [_unknown(t) for t in unique.values() if t.key not in _KNOWN]
    work = unique.get("Wio-Work")
    if work is not None and work.value == "none":
        return findings + _forbidden(unique)
    return findings + _bad_values(unique) + _missing(unique, record.trailers[0])


def _first_of_each(
    trailers: Iterable[Trailer],
) -> tuple[dict[str, Trailer], list[Finding]]:
    """Take the first trailer of each key and report the repeats."""
    unique: dict[str, Trailer] = {}
    repeats: list[Finding] = []
    for trailer in trailers:
        if trailer.key in unique:
            repeats.append(_malformed(trailer, f"`{trailer.key}` is repeated."))
        else:
            unique[trailer.key] = trailer
    return unique, repeats


def _bad_values(unique: dict[str, Trailer]) -> list[Finding]:
    """Judge the form of the value of each known key."""
    found = []
    for key, trailer in unique.items():
        check = _VALUE_CHECKS.get(key)
        problem = check(trailer.value) if check else None
        if problem:
            found.append(_malformed(trailer, f"`{key}` {problem}."))
    return found


def _missing(unique: dict[str, Trailer], first: Trailer) -> list[Finding]:
    """Find the keys a record of a Work needs and does not have."""
    needed = ("Wio-Work", *(_NEEDS_WORK if "Wio-Work" in unique else ()))
    found = [
        _malformed(first, f"`{key}` is missing from the record.", key)
        for key in needed
        if key not in unique
    ]
    judge = unique.get("Wio-Judge")
    if judge is not None and "Wio-Result" not in unique:
        found.append(_malformed(judge, "`Wio-Judge` needs a `Wio-Result`."))
    return found


def _forbidden(unique: dict[str, Trailer]) -> list[Finding]:
    """Find the keys that a `Wio-Work: none` record must not have."""
    return [
        _malformed(t, f"`{t.key}` is not allowed in a `Wio-Work: none` record.")
        for key, t in unique.items()
        if key != "Wio-Work"
    ]


def _work_problem(value: str) -> str | None:
    """Judge the value of `Wio-Work`."""
    if value == "none":
        return None
    ids = value.split(", ")
    if any(_bad_id(i) or i == "none" for i in ids):
        return "must be `none`, or ids without whitespace or commas"
    if len(set(ids)) != len(ids):
        return "lists an id twice"
    return None


def _bad_id(value: str) -> bool:
    """Tell whether a value is not an id."""
    return not value or re.search(r"[\s,]", value) is not None


def _name_problem(value: str) -> str | None:
    """Judge a name: an action, a stage or a result."""
    ok = _NAME.fullmatch(value) is not None
    return None if ok else "must be lowercase letters, digits and hyphens"


def _items_problem(value: str) -> str | None:
    """Judge the value of `Wio-Items`."""
    if any(_bad_id(i) for i in value.split(", ")):
        return "must be ids separated by a comma and one space"
    return None


def _pipeline_problem(value: str) -> str | None:
    """Judge the value of `Wio-Pipeline`."""
    stages = value.split(", ")
    if any(_NAME.fullmatch(stage) is None for stage in stages):
        return (
            "must be stage names of lowercase letters, digits and hyphens "
            "separated by a comma and one space"
        )
    if len(set(stages)) != len(stages):
        return "lists a stage twice"
    return None


def _judge_problem(value: str) -> str | None:
    """Judge the value of `Wio-Judge`."""
    return None if value in {"human", "agent"} else "must be `human` or `agent`"


_VALUE_CHECKS: dict[str, Callable[[str], str | None]] = {
    "Wio-Work": _work_problem,
    "Wio-Action": _name_problem,
    "Wio-Pipeline": _pipeline_problem,
    "Wio-Stage": _name_problem,
    "Wio-Items": _items_problem,
    "Wio-Result": _name_problem,
    "Wio-Judge": _judge_problem,
}


def _finding(
    kind: FindingKind,
    trailer: Trailer,
    message: str,
    key: str | None = None,
) -> Finding:
    """Make a finding at a line."""
    return Finding(kind, key or trailer.key, trailer.text, trailer.number, message)


def _malformed(trailer: Trailer, message: str, key: str | None = None) -> Finding:
    """Make a `malformed` finding at a line."""
    return _finding("malformed", trailer, message, key)


def _unknown(trailer: Trailer) -> Finding:
    """Make an `unknown-key` finding at a line."""
    return _finding("unknown-key", trailer, f"`{trailer.key}` is not a key.")


def _invisible(line: Trailer) -> Finding:
    """Report a `Wio-` line that the reader rejected."""
    message = f"`{line.key}` is in no record that the configured reader reads."
    return _finding("invisible", line, message)
