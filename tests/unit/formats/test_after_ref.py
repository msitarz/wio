# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.formats.after_ref`."""

import pytest

from wio.formats.after_ref import (
    InvalidScopedRef,
    SameWorkRef,
    ScopedRef,
    parse_after_ref,
)


def test_parse_same_work_ref() -> None:
    """Plain action names parse as `SameWorkRef`."""
    # Given a plain action name without a leading `@`
    entry = "define"

    # When parsed
    parsed = parse_after_ref(entry)

    # Then it returns SameWorkRef with that action name
    assert parsed == SameWorkRef("define")


@pytest.mark.parametrize(
    ("entry", "expected"),
    [
        ("@dependencies:deliver", ScopedRef("dependencies", "deliver")),
        ("@descendants:ship", ScopedRef("descendants", "ship")),
    ],
    ids=["dependencies", "descendants"],
)
def test_parse_valid_scoped_ref(entry: str, expected: ScopedRef) -> None:
    """Valid `@dependencies:` and `@descendants:` entries parse as `ScopedRef`."""
    # Given a valid scoped after reference
    # When parsed
    parsed = parse_after_ref(entry)

    # Then it returns the expected ScopedRef
    assert parsed == expected


@pytest.mark.parametrize(
    "entry",
    ["@siblings:deliver", "@dependencies:", "@descendants:", "@dependencies", "@"],
    ids=["unknown-prefix", "empty-deps", "empty-desc", "bare-prefix", "bare-at"],
)
def test_parse_invalid_scoped_ref(entry: str) -> None:
    """Malformed `@`-prefixed entries parse as `InvalidScopedRef`."""
    # Given a malformed `@`-prefixed entry
    # When parsed
    parsed = parse_after_ref(entry)

    # Then it returns InvalidScopedRef preserving the raw string
    assert parsed == InvalidScopedRef(entry)
