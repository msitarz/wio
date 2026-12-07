# SPDX-License-Identifier: Apache-2.0
"""Validation and parsing for `WIO_AUTO` human-gate bypass mode."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from wio.env.ports import Environment


def auto_mode(environment: Environment) -> bool:
    """Read and validate `WIO_AUTO` from `environment`.

    Returns `False` when `WIO_AUTO` is unset or when, after stripping ASCII
    whitespace and lowercasing, it is `""`, `"0"`, `"false"`, `"no"`, or
    `"off"`. Returns `True` for `"1"`, `"true"`, `"yes"`, or `"on"`.

    Args:
        environment: Environment port providing `WIO_AUTO`.

    Returns:
        Whether human approval gates should be bypassed.

    Raises:
        WioError: If `WIO_AUTO` holds any value outside the accepted set; the
            message names `WIO_AUTO` and lists the accepted values.
    """
    if environment.get("WIO_AUTO") is None:
        return False
    raise NotImplementedError
