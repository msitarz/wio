# SPDX-License-Identifier: Apache-2.0
"""Write the stage guidance for a context bundle.

The builder reads the configured stage and uses the skill location supplied by
composition so the guidance can refer to the same skill as the header.
"""

from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from wio.models.skill import FoundSkill
    from wio.ports import Settings


_SKILL_ESCAPES: Final = str.maketrans({"\n": r"\n", "\r": r"\r", "\\": r"\\"})


def escape_skill_field(text: str) -> str:
    """Keep a skill name or directory on one displayed line.

    Args:
        text: The original skill name or directory.

    Returns:
        The text with backslashes, line feeds and carriage returns escaped.
    """
    return text.translate(_SKILL_ESCAPES)


def _human_gate_guidance(
    stage_name: str,
    *,
    auto: bool,
    work_id: str | None,
    action: str | None,
) -> str:
    """Return human-approval guidance for a pure `judge = "human"` gate."""
    if auto:
        return (
            "Human approval gate. `WIO_AUTO` is active and bypasses human "
            "confirmation; no human gate record is needed."
        )
    target = (
        f"{work_id} {action} {stage_name}"
        if work_id is not None and action is not None
        else "<work> <action> <stage>"
    )
    return (
        "Human approval gate. Ask the driver to confirm and record the "
        f"result with `wio trailers {target} --result <r> --judge human`."
    )


def stage_guidance(
    settings: Settings,
    stage_name: str,
    skill: FoundSkill | None,
    *,
    auto: bool = False,
    work_id: str | None = None,
    action: str | None = None,
) -> str:
    r"""Give a session the guidance for its stage.

    In the displayed skill name and directory, backslash, line feed and
    carriage return become `\\`, `\n` and `\r`, respectively. The caller's
    configured name and lookup result keep their original values.

    Args:
        settings: Gives the configured stage, which has exactly one of a goal
            and a skill.
        stage_name: The name of the configured stage.
        skill: The caller's lookup result for a stage that names a skill, or
            `None` for a stage with a goal.
        auto: When `True` and `stage` is a pure `judge = "human"` gate, report
            that `WIO_AUTO` bypasses human confirmation.
        work_id: Optional Work id interpolated into human-gate guidance.
        action: Optional action name interpolated into human-gate guidance.

    Returns:
        The goal unchanged, including an empty goal, human-gate guidance, or
        one line directing the session to the skill's repository-relative
        `SKILL.md` and other files.

    Raises:
        ConfigurationError: The config cannot be loaded.
        KeyError: The config does not declare the stage.
        ValueError: A stage without a goal lacks a skill name or lookup result.
    """
    stage = settings.load().stages[stage_name]
    if stage.goal is not None:
        return stage.goal
    if stage.judge == "human":
        return _human_gate_guidance(
            stage_name, auto=auto, work_id=work_id, action=action
        )
    if stage.skill is None or skill is None:
        message = f"Stage `{stage_name}` requires a configured and resolved skill."
        raise ValueError(message)
    name = escape_skill_field(stage.skill)
    directory = escape_skill_field(skill.directory)
    return (
        f"This stage's procedure is the skill `{name}`. Read "
        f"`{directory}/SKILL.md` and follow it; "
        "its other files are in the same directory."
    )
