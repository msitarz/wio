# SPDX-License-Identifier: Apache-2.0
"""Typed boundary for reading and shape-checking `Wio-*` commit records."""

from collections.abc import Sequence

from wio.models.config import Reader
from wio.models.records import Finding, Reading, Record

def read(message: str, reader: Reader) -> Reading:
    """Read `Wio-*` records from a message according to the configured reader.

    Guarantees:
        - Under `"scan"`, reads every paragraph consisting exclusively of
          trailer lines (ignoring fenced code blocks and `#`-prefixed comment
          lines) that contains at least one `Wio-` trailer.
        - Under `"git"`, reads only the final paragraph as git trailers do.
        - Recognizes `Wio-Pipeline` alongside the other six `Wio-*` keys and
          collects rejected `Wio-` lines in `Reading.rejected`.
        - Performs no form validation, file I/O, or git queries.

    Args:
        message: Full commit message or pull request body.
        reader: Configured `trailers.reader` (`"scan"` or `"git"`).

    Returns:
        Parsed records in message order plus rejected `Wio-` lines.
    """
    ...

def check_shape(message: str, reader: Reader) -> list[Finding]:
    """Judge the syntactic form of every `Wio-*` record in a message.

    Guarantees:
        - Recognizes all seven keys in `wio.formats.rendering.KEYS`, including
          `Wio-Pipeline` (never reporting `Wio-Pipeline` as `unknown-key`).
        - Keeps `Wio-Pipeline` optional on Work records so legacy records
          without `Wio-Pipeline` remain shape-valid.
        - Validates `Wio-Pipeline` when present on a Work record as a
          non-empty, comma-and-single-space-separated (`", "`) sequence of
          distinct stage names each matching `[a-z0-9][a-z0-9-]*`; empty
          values, wrong separators (`build,review`, `build,  review`, leading
          or trailing commas), invalid stage names, and repeated stage names
          produce `Finding("malformed", "Wio-Pipeline", ...)`.
        - Rejects `Wio-Pipeline` in a `Wio-Work: none` record with
          `Finding("malformed", "Wio-Pipeline", ...)`.
        - Reports findings sorted by 1-based line number; performs no I/O.

    Args:
        message: Full commit message or pull request body.
        reader: Configured `trailers.reader` (`"scan"` or `"git"`).

    Returns:
        Shape findings in ascending message line order.
    """
    ...

def read_paragraph(
    block: Sequence[tuple[int, str]],
    *,
    unindented_comma: bool = False,
) -> Record | None:
    """Parse one paragraph of `(line_number, text)` lines into a `Record`.

    Guarantees:
        - Unfolds RFC 822 space- or tab-indented continuations for any
          preceding trailer.
        - When `unindented_comma` is true, also unfolds unindented non-trailer
          lines following a `Wio-` trailer whose accumulated value ends with
          `,`.
        - Preserves the opening line's `Trailer.number` and `Trailer.text` and
          returns only `Wio-` trailers when every line parses as a trailer or
          valid continuation, or `None` otherwise.

    Args:
        block: Non-blank lines of a paragraph as `(1-based number, raw text)`.
        unindented_comma: Whether unindented continuations after
            comma-terminated `Wio-` trailers are accepted.

    Returns:
        Parsed `Record` when valid and containing a `Wio-` trailer, else `None`.
    """
    ...
