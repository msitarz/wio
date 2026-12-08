# SPDX-License-Identifier: Apache-2.0
"""Validate fully qualified git ref names for `[actions.<name>].completion_ref`."""

def is_valid_completion_ref(ref: str) -> bool:
    """Tell whether `ref` is a valid fully qualified git ref under `refs/`.

    Accepts exact ref names under `refs/` that satisfy git's ref-format rules.
    Rejects shorthand names, wildcard patterns, object IDs, and revision
    expressions.

    Args:
        ref: The candidate ref string from configuration.

    Returns:
        `True` when `ref` is a valid exact ref name under `refs/`.
    """
    ...
