# SPDX-License-Identifier: Apache-2.0
"""Typed boundary for rendering `Wio-*` commit-message records."""

from collections.abc import Mapping
from typing import Final

KEYS: Final[tuple[str, ...]]
"""The seven `Wio-*` record keys in canonical emission order.

Guarantees:
    - Contains exactly `("Wio-Work", "Wio-Action", "Wio-Pipeline",
      "Wio-Stage", "Wio-Items", "Wio-Result", "Wio-Judge")`.
    - Places `Wio-Pipeline` immediately after `Wio-Action`.
"""

def render(fields: Mapping[str, str]) -> str:
    r"""Render the fields of one record as a paragraph of trailers.

    Guarantees:
        - Accepts any subset of the seven keys in `KEYS` (`Wio-Work`,
          `Wio-Action`, `Wio-Pipeline`, `Wio-Stage`, `Wio-Items`,
          `Wio-Result`, `Wio-Judge`).
        - Emits one `Key: value\n` line per present key in `KEYS` order,
          placing `Wio-Pipeline` immediately after `Wio-Action`, regardless of
          input mapping order.
        - Omits keys absent from `fields` and writes values verbatim.
        - Pure and deterministic; performs no I/O.

    Args:
        fields: Mapping from `Wio-*` key name to trailer value.

    Returns:
        Rendered trailer paragraph ending in a newline (or `""` when empty).

    Raises:
        ValueError: If `fields` contains any key outside `KEYS`, naming the
            unknown key in the message.
    """
    ...
