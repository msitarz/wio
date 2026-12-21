# SPDX-License-Identifier: Apache-2.0
"""What `wio config check` prints and exits with, from one load.

The module renders through `wio.formats` and imports `json` only for `--json`,
as the rules of the command line ask.
"""

from typing import TYPE_CHECKING, Final

from wio.models.diagnostics import has_error
lazy from wio.formats import render_check

if TYPE_CHECKING:
    from wio.config.loader import Loaded


PASSED: Final = "Config check passed!"
"""What a text run says when it found no diagnostic, in plain text."""

DESCRIBE_HINT: Final = "Run `wio describe config` for valid settings and keys."
"""Footer appended in text mode when diagnostics include an unknown key."""


def report(loaded: Loaded, *, as_json: bool) -> tuple[str, int]:
    """Say what `wio config check` writes and how it exits for one load.

    The diagnostics of `loaded` are already sorted, so none is reordered here.
    The rendering goes through `render_check` with `DESCRIBE_HINT` appended in
    text mode only when at least one diagnostic reports an unknown key.

    Args:
        loaded: What `load_config` returned: every diagnostic of the shape and of
            `wio.config.CHECKS`, with a syntax error as the one diagnostic.
        as_json: Whether to write an array of objects with `severity`, `where`
            and `message`, `[]` for none, instead of one line per diagnostic.

    Returns:
        The text for standard output, each diagnostic ending in a newline, and
        the exit code: 0 when no diagnostic is an error, so warnings and notes
        never fail a check, and 1 when any is. With no diagnostic at all, text
        is `PASSED` and JSON is `[]`; a run with only warnings or notes prints
        them and not `PASSED`.
    """
    found = loaded.diagnostics
    failed = has_error(found)
    has_unknown_key = any(d.message.startswith("unknown key ") for d in found)
    footer = DESCRIBE_HINT if has_unknown_key else None
    return render_check(found, as_json=as_json, passes=PASSED, footer=footer), int(
        failed
    )
