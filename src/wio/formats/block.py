# SPDX-License-Identifier: Apache-2.0
"""The reader of the metadata block that opens a file."""

import re
from typing import TYPE_CHECKING

from wio.formats.errors import MetadataBlockError, TomlSyntaxError
from wio.formats.schema import (
    METADATA_COMMENT_CLOSE,
    METADATA_COMMENT_OPEN,
    METADATA_FRONT_MATTER_DELIMITER,
    METADATA_MARKER_KEY,
    METADATA_MARKER_VERSION,
)
from wio.models.block import MetadataBlock
lazy from wio.formats.toml import decode_toml

if TYPE_CHECKING:
    from wio.models.block import BlockForm

_MARKER_KEY = re.compile(r"^[ \t]*wio[ \t]*=", re.MULTILINE)
_FRONT_MATTER_CLOSE = re.compile(r"^\+\+\+[ \t]*\r?$", re.MULTILINE)
_LINE_END = re.compile(r"\r?\n")
_BYTE_ORDER_MARK = "﻿"
_VERSION = METADATA_MARKER_VERSION
_UNCLOSED_COMMENT = "The metadata block does not close with `-->`"
_UNCLOSED_FRONT_MATTER = "The metadata block does not close with `+++`"
_BAD_MARKER = "The `wio` marker must be the integer 1, the only version wio knows"


def read_metadata_block(text: str) -> MetadataBlock | None:
    """Split a text into its metadata block and its body.

    The block is a `<!-- wio ... -->` comment or `+++` front matter on the
    first line of the text, after an optional leading U+FEFF. The comment ends
    at the first `-->`. CRLF and LF read alike. It reads no file, and it loads
    no TOML decoder for a text that has no block.

    Args:
        text: The text of a file, decoded as UTF-8.

    Returns:
        The block with its form, version, data and body, or `None` for a text
        that has no block, or whose `+++` front matter has no `wio =` in it,
        closed or not.

    Raises:
        MetadataBlockError: The block claims to be wio's but does not close,
            is not valid TOML, or has a `wio` marker other than the integer 1.
            It carries the line of the text.
    """
    first, _, rest = text.removeprefix(_BYTE_ORDER_MARK).partition("\n")
    match first.rstrip():
        case _ if first.rstrip() == METADATA_COMMENT_OPEN:
            return _read_comment(rest)
        case _ if first.rstrip() == METADATA_FRONT_MATTER_DELIMITER:
            return _read_front_matter(rest)
        case _:
            return None


def _read_comment(rest: str) -> MetadataBlock:
    """Read a comment block whose opening line was found."""
    end = rest.find(METADATA_COMMENT_CLOSE)
    if end < 0:
        raise MetadataBlockError(_UNCLOSED_COMMENT, 1)
    toml_text = rest[:end]
    data, version = _decode_block(toml_text, required=False)
    body, start = _split_body(
        rest[end + len(METADATA_COMMENT_CLOSE) :], _line_after(toml_text)
    )
    return _block("comment", version, data, body, start)


def _read_front_matter(rest: str) -> MetadataBlock | None:
    """Read `+++` front matter whose opening line was found."""
    close = _FRONT_MATTER_CLOSE.search(rest)
    toml_text = rest if close is None else rest[: close.start()]
    if _MARKER_KEY.search(toml_text) is None:
        return None
    if close is None:
        raise MetadataBlockError(_UNCLOSED_FRONT_MATTER, 1)
    data, version = _decode_block(toml_text, required=True)
    body, start = _split_body(rest[close.end() :], _line_after(toml_text))
    return _block("front-matter", version, data, body, start)


def _line_after(toml_text: str) -> int:
    """Give the line that holds the closing delimiter."""
    return 2 + toml_text.count("\n")


def _split_body(after: str, line: int) -> tuple[str, int]:
    """Split off the body that follows the closing delimiter."""
    ending = _LINE_END.match(after)
    if ending is not None:
        return after[ending.end() :], line + 1
    if not after:
        return "", line + 1
    return after, line


def _decode_block(toml_text: str, *, required: bool) -> tuple[dict[str, object], int]:
    """Decode the TOML of a block and take its marker out."""
    try:
        data = decode_toml(toml_text)
    except TomlSyntaxError as error:
        raise MetadataBlockError(error.message, error.line + 1) from error
    if METADATA_MARKER_KEY not in data and not required:
        return data, _VERSION
    marker = data.pop(METADATA_MARKER_KEY, None)
    if type(marker) is not int or marker != _VERSION:
        raise MetadataBlockError(_BAD_MARKER, _marker_line(toml_text))
    return data, marker


def _marker_line(toml_text: str) -> int:
    """Find the line of the `wio` key."""
    found = _MARKER_KEY.search(toml_text)
    if found is None:
        return 1
    return 2 + toml_text.count("\n", 0, found.start())


def _block(
    form: BlockForm, version: int, data: dict[str, object], body: str, start: int
) -> MetadataBlock:
    """Build the block."""
    return MetadataBlock(form, version, data, body, start)
