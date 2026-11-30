# SPDX-License-Identifier: Apache-2.0
"""Deterministic text and JSON renderers for `wio next`."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from wio.next.state import NextStep


def render_steps(steps: Sequence[NextStep], *, as_json: bool = False) -> str:
    """Render all ready `NextStep` items as deterministic text or JSON.

    In text mode, prints each ready Work's id, title, action, stage,
    fresh-session and human-judged indicators, `wio context <work> <action>
    <stage>` command, and follow-up instruction to run `wio next` again once
    committed (or a clear message when no Work is ready). In JSON mode, emits a
    single-line JSON array of objects carrying `work_id`, `title`, `status`,
    `action`, `stage`, `gate`, `session`, `judge`, `reason`, `blocked_by`,
    `command`, and `follow_up` (`[]` when empty).

    Args:
        steps: Ready `NextStep` items in deterministic order.
        as_json: When true, render as single-line JSON; otherwise render text.

    Returns:
        Deterministic output ending in a single newline.
    """
    del steps, as_json
    raise NotImplementedError


def render_step(step: NextStep, *, as_json: bool = False) -> str:
    """Render one Work's `NextStep` (ready, blocked, or done) as text or JSON.

    Args:
        step: The evaluated `NextStep` for the requested Work.
        as_json: When true, render as a single-line JSON object; otherwise
            render text.

    Returns:
        Deterministic output ending in a single newline.
    """
    del step, as_json
    raise NotImplementedError
