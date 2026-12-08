# SPDX-License-Identifier: Apache-2.0
"""Typed representation and parser for `[actions.<name>].after` entries."""

from dataclasses import dataclass
from typing import Literal

from wio.formats.schema import DEPENDENCIES_ACTION_PREFIX, DESCENDANTS_ACTION_PREFIX

type AfterScope = Literal["dependencies", "descendants"]
"""Cross-Work scope prefix accepted in `[actions.<name>].after`."""

_SCOPE_PREFIXES: tuple[tuple[str, AfterScope], ...] = (
    (DEPENDENCIES_ACTION_PREFIX, "dependencies"),
    (DESCENDANTS_ACTION_PREFIX, "descendants"),
)


@dataclass(frozen=True)
class SameWorkRef:
    """Reference to an action on the same Work.

    Attributes:
        action: Declared action name on the same Work (never starts with `@`).
    """

    action: str


@dataclass(frozen=True)
class ScopedRef:
    """Reference to an action on related Works via `@dependencies:` or `@descendants:`.

    Attributes:
        scope: Whether the target action must complete on `depends_on` Works
            (`"dependencies"`) or on all descendant Works (`"descendants"`).
        action: Non-empty target action name after the scope prefix.
    """

    scope: AfterScope
    action: str


@dataclass(frozen=True)
class InvalidScopedRef:
    """Malformed `@`-prefixed `after` entry.

    Covers unknown `@` prefixes (e.g. `@siblings:deliver`), bare prefixes
    without a colon (e.g. `@dependencies`), and empty action names
    (e.g. `@dependencies:`).

    Attributes:
        raw: The original invalid entry string.
    """

    raw: str


type AfterRef = SameWorkRef | ScopedRef | InvalidScopedRef
"""Algebraic data type for one parsed `[actions.<name>].after` entry."""


def parse_after_ref(entry: str) -> AfterRef:
    """Parse one `[actions.<name>].after` entry into its typed variant.

    Args:
        entry: One string from `[actions.<name>].after`.

    Returns:
        `SameWorkRef` for plain names, `ScopedRef` for valid
        `@dependencies:<action>` or `@descendants:<action>`, or
        `InvalidScopedRef` for any other `@`-prefixed string.
    """
    if not entry.startswith("@"):
        return SameWorkRef(entry)
    for prefix, scope in _SCOPE_PREFIXES:
        if entry.startswith(prefix):
            action = entry.removeprefix(prefix)
            return ScopedRef(scope, action) if action else InvalidScopedRef(entry)
    return InvalidScopedRef(entry)
