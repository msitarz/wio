#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Post-edit hook shared by Claude Code, OpenAI Codex CLI, and Antigravity.

Usage: `scripts/post_edit_hook.py <claude|codex|antigravity>`

Thin executable shim delegating to `scripts.post_edit.cli.main` while keeping
stdlib-only `-S` startup compatible with direct script invocation.
"""

import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    """Ensure the repository root is importable and run `scripts.post_edit.cli.main`.

    Args:
        argv: Optional CLI argument list (defaults to `sys.argv[1:]`).

    Returns:
        Process exit code (`0` or `2`).
    """
    repo_dir = str(Path(__file__).resolve().parent.parent)
    if repo_dir not in sys.path:
        sys.path.insert(0, repo_dir)
    from scripts.post_edit.cli import main as cli_main

    return cli_main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
