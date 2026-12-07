# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.env.auto_mode` (AC-1)."""

from pathlib import Path

import pytest

from tests.fakes import FakeEnvironment
from wio.env import auto_mode
from wio.errors import WioError


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        " \t\n\r\f\v ",
        "0",
        "false",
        "FALSE",
        "False",
        "no",
        "NO",
        "off",
        " OFF \n",
    ],
)
def test_auto_mode_classifies_disabled_values(value: str | None) -> None:
    """AC-1: unset, empty, whitespace, 0, false, no, and off return False."""
    # Given an environment with WIO_AUTO unset or set to a disabled value
    variables = {} if value is None else {"WIO_AUTO": value}
    environment = FakeEnvironment(Path(), variables)

    # When auto_mode evaluates the environment
    result = auto_mode(environment)

    # Then it returns False and read WIO_AUTO through the port
    assert result is False
    assert environment.reads == ["WIO_AUTO"]


@pytest.mark.parametrize(
    "value",
    ["1", "true", "TRUE", "True", "yes", "YES", "on", " ON \t\r"],
)
def test_auto_mode_classifies_enabled_values(value: str) -> None:
    """AC-1: 1, true, yes, and on (with whitespace/case variants) return True."""
    # Given an environment with WIO_AUTO set to an enabled value
    environment = FakeEnvironment(Path(), {"WIO_AUTO": value})

    # When auto_mode evaluates the environment
    result = auto_mode(environment)

    # Then it returns True and read WIO_AUTO through the port
    assert result is True
    assert environment.reads == ["WIO_AUTO"]


@pytest.mark.parametrize("value", ["maybe", "2", "enable", "\u00a0true"])
def test_auto_mode_rejects_invalid_values(value: str) -> None:
    """AC-1: invalid WIO_AUTO values raise WioError naming WIO_AUTO and values."""
    # Given an environment with WIO_AUTO set to an invalid value
    environment = FakeEnvironment(Path(), {"WIO_AUTO": value})

    # When auto_mode evaluates the environment
    with pytest.raises(WioError) as exc_info:
        auto_mode(environment)

    # Then WioError names WIO_AUTO and lists the accepted values
    message = str(exc_info.value)
    assert "WIO_AUTO" in message
    for token in ("1", "true", "yes", "on", "0", "false", "no", "off"):
        assert token in message
