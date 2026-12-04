# SPDX-License-Identifier: Apache-2.0
"""Helper for building a `frozendict`."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping


def freeze[K, V](mapping: Mapping[K, V]) -> frozendict[K, V]:
    """Freeze a mapping.

    Args:
        mapping: The mapping to copy.

    Returns:
        An immutable `frozendict` with the same items, hashable when its keys
        and values are.
    """
    return frozendict(mapping)
