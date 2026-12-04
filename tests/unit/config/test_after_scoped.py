# SPDX-License-Identifier: Apache-2.0
"""Unit tests for scoped `@dependencies:` and `@descendants:` entries in `after`."""

import pytest

from tests.unit.config.fakes import ROOT, MemoryFileSystem, make_config
from wio.config import pipelines
from wio.config.checks import CheckInputs
from wio.models.config import Action

_INPUTS = CheckInputs(ROOT, MemoryFileSystem({}))


def _action(after: tuple[str, ...] = ()) -> Action:
    """Build an Action with the given `after` entries."""
    return Action("action", after=after)


def test_accepts_valid_scoped_after_references() -> None:
    """AC-1: valid `@dependencies:<action>` and `@descendants:<action>` pass check."""
    # Given a config where deliver lists define and both scoped references
    config = make_config(
        actions={
            "define": _action(),
            "deliver": _action(
                after=("define", "@dependencies:deliver", "@descendants:deliver")
            ),
        }
    )

    # When check_actions runs
    found = list(pipelines.check_actions(config, _INPUTS))

    # Then no diagnostics are produced
    assert found == []


def test_rejects_unknown_at_prefix_in_after() -> None:
    """AC-1: an unknown `@` prefix in `after` produces an error naming the entry."""
    # Given a config where after contains "@siblings:deliver"
    config = make_config(
        actions={
            "deliver": _action(after=("@siblings:deliver",)),
        }
    )

    # When check_actions runs
    found = list(pipelines.check_actions(config, _INPUTS))

    # Then an error diagnostic is returned naming "@siblings:deliver"
    assert len(found) == 1
    assert found[0].severity == "error"
    assert found[0].where == "actions.deliver.after[0]"
    assert "`@siblings:deliver`" in found[0].message


@pytest.mark.parametrize(
    "entry",
    ["@dependencies:", "@descendants:"],
    ids=["empty-dependencies", "empty-descendants"],
)
def test_rejects_empty_action_name_in_scoped_after(entry: str) -> None:
    """AC-1: a scoped `after` entry with an empty action name produces an error."""
    # Given a config where after contains a scoped prefix with no action name
    config = make_config(actions={"deliver": _action(after=(entry,))})

    # When check_actions runs
    found = list(pipelines.check_actions(config, _INPUTS))

    # Then an error diagnostic is returned naming the invalid entry
    assert len(found) == 1
    assert found[0].severity == "error"
    assert found[0].where == "actions.deliver.after[0]"
    assert f"`{entry}`" in found[0].message


def test_rejects_unknown_target_action_in_scoped_after() -> None:
    """AC-1: a scoped `after` entry targeting an undeclared action produces an error."""
    # Given a config where after contains "@dependencies:nonexistent"
    config = make_config(
        actions={"deliver": _action(after=("@dependencies:nonexistent",))}
    )

    # When check_actions runs
    found = list(pipelines.check_actions(config, _INPUTS))

    # Then an error diagnostic is returned naming the invalid entry
    assert len(found) == 1
    assert found[0].severity == "error"
    assert found[0].where == "actions.deliver.after[0]"
    assert "`@dependencies:nonexistent`" in found[0].message


def test_scoped_self_reference_does_not_trigger_same_work_cycle() -> None:
    """AC-1: `@dependencies:deliver` on `deliver` is not a same-Work `after` cycle."""
    # Given a config where deliver has a scoped self-ref and a/b form a same-Work cycle
    config = make_config(
        actions={
            "define": _action(),
            "deliver": _action(after=("define", "@dependencies:deliver")),
            "a": _action(after=("b",)),
            "b": _action(after=("a",)),
        }
    )

    # When check_actions runs
    found = list(pipelines.check_actions(config, _INPUTS))

    # Then only the same-Work cycle is reported, not deliver's scoped self-ref
    assert [d.where for d in found] == ["actions.a.after"]
    assert "`a` and `b` come after one another" in found[0].message
