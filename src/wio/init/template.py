# SPDX-License-Identifier: Apache-2.0
"""Minimal starter `.agents/wio/config.toml` generator."""

CONFIG_PATH = ".agents/wio/config.toml"
"""Repo-relative POSIX path of the project config file (`.agents/wio/config.toml`)."""

_MINIMAL_CONFIG = """\
# Minimal wio workflow configuration.

[actions.deliver]
description = "Implement the Work and review the result."

[stages.implement]
goal = "Implement what the Work contract specifies and verify all checks."

[stages.review]
gate = true
session = "fresh"
goal = "Review the implementation against the Work contract."

[works.defaults.actions]
deliver = ["implement", "review"]
"""


def minimal_config() -> str:
    """Return deterministic minimal `.agents/wio/config.toml` content.

    Returns:
        Starter TOML with LF line endings and a single trailing newline.
    """
    return _MINIMAL_CONFIG
