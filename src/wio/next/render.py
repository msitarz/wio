# SPDX-License-Identifier: Apache-2.0
"""Deterministic text and JSON renderers for `wio next`."""

from dataclasses import asdict
from textwrap import indent
from typing import TYPE_CHECKING

from wio.formats import encode_json

if TYPE_CHECKING:
    from collections.abc import Sequence

    from wio.next.state import CompletionBlocker, NextStep


def render_steps(steps: Sequence[NextStep], *, as_json: bool = False) -> str:
    """Render the supplied `NextStep` items as deterministic text or JSON.

    In text mode, prints each ready Work's id, title, action, stage,
    fresh-session and human-judged indicators, optional `prolog:` and
    `next metadata:` lines, `wio context <work> <action> <stage>` command,
    and follow-up instruction to run `wio next` again once committed (or a
    clear message when no Work is ready). In JSON mode, emits a single-line
    JSON array of objects carrying `work_id`, `title`, `status`, `action`,
    `stage`, `gate`, `session`, `judge`, `reason`, `blocked_by`, `command`,
    `follow_up`, and optional `prolog`, `epilogs`, `completion_blockers`, and
    `next_metadata` (`[]` when empty).

    Args:
        steps: Visible `NextStep` items in deterministic order.
        as_json: When true, render as single-line JSON; otherwise render text.

    Returns:
        Deterministic output ending in a single newline.
    """
    if as_json:
        return encode_json([_step_dict(step) for step in steps]) + "\n"
    if not steps:
        return "No Works are ready.\n"
    blocks = ["\n".join(_format_step_lines(step)) for step in steps]
    return "\n\n".join(blocks) + "\n"


def render_step(step: NextStep, *, as_json: bool = False) -> str:
    """Render one Work's `NextStep` (ready, blocked, or done) as text or JSON.

    Args:
        step: The evaluated `NextStep` for the requested Work.
        as_json: When true, render as a single-line JSON object; otherwise
            render text.

    Returns:
        Deterministic output ending in a single newline.
    """
    if as_json:
        return encode_json(_step_dict(step)) + "\n"
    return "\n".join(_format_step_lines(step)) + "\n"


def _command(step: NextStep) -> str | None:
    """Build the `wio context` command for a ready step, or `None`."""
    if step.status != "ready" or step.action is None or step.stage is None:
        return None
    return f"wio context {step.work_id} {step.action} {step.stage}"


def _follow_up(step: NextStep) -> str | None:
    """Build the post-stage follow-up instruction for a ready step, or `None`."""
    if step.status != "ready":
        return None
    match (step.session, step.judge):
        case ("fresh", "human"):
            return (
                "Run in a fresh session and confirm with the human driver, "
                f"then run `wio next {step.work_id}` once committed."
            )
        case ("fresh", _):
            return (
                f"Run in a fresh session, then run `wio next {step.work_id}` "
                "once committed."
            )
        case (_, "human"):
            return (
                "Confirm with the human driver, then run "
                f"`wio next {step.work_id}` once committed."
            )
        case _:
            return f"Run `wio next {step.work_id}` once this stage is committed."


def _step_dict(step: NextStep) -> dict[str, object]:
    """Convert a `NextStep` into its contract JSON dictionary."""
    result: dict[str, object] = {
        "work_id": step.work_id,
        "title": step.title,
        "status": step.status,
        "action": step.action,
        "stage": step.stage,
        "gate": step.gate,
        "session": step.session,
        "judge": step.judge,
        "reason": step.reason,
        "blocked_by": list(step.blocked_by),
        "command": _command(step),
        "follow_up": _follow_up(step),
    }
    result.update(_optional_step_fields(step))
    return result


def _optional_step_fields(step: NextStep) -> dict[str, object]:
    """Build optional `NextStep` JSON keys when present."""
    pairs: tuple[tuple[str, object], ...] = (
        ("prolog", step.prolog),
        ("next_metadata", step.next_metadata),
        ("epilogs", [asdict(epilog) for epilog in step.epilogs] or None),
        (
            "completion_blockers",
            [asdict(blocker) for blocker in step.completion_blockers] or None,
        ),
    )
    return {key: value for key, value in pairs if value is not None}


def _stage_tags(step: NextStep) -> str:
    """Format optional stage metadata tags for text output."""
    tags: list[str] = []
    if step.gate:
        tags.append("gate")
    if step.session == "fresh":
        tags.append("session: fresh")
    if step.judge == "human":
        tags.append("judge: human")
    return f" [{', '.join(tags)}]" if tags else ""


def _format_step_lines(step: NextStep) -> list[str]:
    """Render one `NextStep` as indented text lines."""
    lines = _status_lines(step)
    for epilog in step.epilogs:
        timing = "available" if epilog.available else "after successful completion"
        lines.append(
            _guidance_line(f"epilog ({epilog.action}, {timing})", epilog.instruction)
        )
    return lines


def _guidance_line(label: str, instruction: str) -> str:
    """Label an instruction and align any continuation lines below it."""
    return f"  {label}: {indent(instruction, '    ').removeprefix('    ')}"


def _status_lines(step: NextStep) -> list[str]:
    """Format the status and any instructions for the proposed stage."""
    header = f"{step.work_id}  {step.title}" if step.title else step.work_id
    match step.status:
        case "ready":
            return [
                header,
                f"  stage: {step.action} / {step.stage}{_stage_tags(step)}",
                f"  reason: {step.reason}",
                *(
                    [_guidance_line("prolog", step.prolog)]
                    if step.prolog is not None
                    else []
                ),
                *(
                    [_guidance_line("next metadata", step.next_metadata)]
                    if step.next_metadata is not None
                    else []
                ),
                f"  command: {_command(step)}",
                f"  follow-up: {_follow_up(step)}",
            ]
        case "blocked":
            return _format_blocked_lines(header, step)
        case "done":
            return [
                header,
                "  status: done",
                f"  reason: {step.reason}",
            ]


def _format_blocked_lines(header: str, step: NextStep) -> list[str]:
    """Format text lines for a blocked `NextStep`, including ref blockers."""
    lines = [header, "  status: blocked"]
    if step.blocked_by:
        lines.append(f"  blocked by: {', '.join(step.blocked_by)}")
    lines.append(f"  reason: {step.reason}")
    lines.extend(
        f"  awaiting ref: {blocker.work_id} / {blocker.action} -> "
        f"{blocker.ref} ({blocker.reason}): {_blocker_advice(blocker)}"
        for blocker in step.completion_blockers
    )
    return lines


def _blocker_advice(blocker: CompletionBlocker) -> str:
    """Return actionable text advice for one completion-ref blocker."""
    match blocker.reason:
        case "ref_unavailable":
            return f"check or fetch `{blocker.ref}` locally."
        case "awaiting_ref":
            return (
                f"land the current `{blocker.action}` run on `{blocker.ref}` "
                "and use a checkout that includes the landed result."
            )
        case "local_incomplete":
            return f"finish `{blocker.action}` locally first."
        case "no_stage_records":
            return "landing requires recorded stage evidence."
