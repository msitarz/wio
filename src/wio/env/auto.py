# SPDX-License-Identifier: Apache-2.0
"""Validation and parsing for `WIO_AUTO` human-gate bypass mode."""

from typing import TYPE_CHECKING

from wio.errors import WioError

if TYPE_CHECKING:
    from wio.env.ports import Environment

_ASCII_WHITESPACE = " \t\n\r\f\v"
_DISABLED_VALUES = frozenset({"", "0", "false", "no", "off"})
_ENABLED_VALUES = frozenset({"1", "true", "yes", "on"})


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
    raw = environment.get("WIO_AUTO")
    if raw is None:
        return False
    normalized = raw.strip(_ASCII_WHITESPACE).lower()
    match normalized:
        case value if value in _DISABLED_VALUES:
            return False
        case value if value in _ENABLED_VALUES:
            return True
        case _:
            message = (
                f"Invalid WIO_AUTO value {raw!r}; expected one of "
                "1, true, yes, on (enabled) or empty, 0, false, no, off (disabled)."
            )
            raise WioError(message)
