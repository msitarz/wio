# SPDX-License-Identifier: Apache-2.0
"""Minimal starter `.agents/wio/config.toml` generator."""

CONFIG_PATH = ".agents/wio/config.toml"
"""Repo-relative POSIX path of the project config file (`.agents/wio/config.toml`)."""


def minimal_config() -> str:
    """Return deterministic minimal `.agents/wio/config.toml` content.

    Returns:
        Starter TOML with LF line endings and a single trailing newline.
    """
    msg = "minimal_config is implemented in the implementation stage"
    raise NotImplementedError(msg)
