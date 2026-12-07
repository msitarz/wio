# SPDX-License-Identifier: Apache-2.0
"""Typed boundary for minimal starter `.agents/wio/config.toml` generation."""

CONFIG_PATH: str
"""Repo-relative POSIX path of the project config file (`.agents/wio/config.toml`)."""

def minimal_config() -> str:
    """Return deterministic minimal `.agents/wio/config.toml` content.

    Guarantees:
        - UTF-8 text with LF line endings and a single trailing newline.
        - Byte-identical across repeated calls with no timestamps.
        - Declares `[actions.deliver]`, `[stages.implement]` (with `goal`),
          `[stages.review]` (with `gate = true`, `session = "fresh"`, `goal`),
          and `[works.defaults.actions]` (`deliver = ["implement", "review"]`).
        - Passes `wio config check` with zero diagnostics.
    """
    ...
