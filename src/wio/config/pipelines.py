# SPDX-License-Identifier: Apache-2.0
"""The checks of the names that pipelines use for one another.

Every function is a `Check` of `wio.config.checks`: it reads the `Config` and
returns diagnostics, and never raises for a problem of the config. A check
judges the best-effort `Config` as it stands and only names, so an item that the
shape dropped is gone and the indexes after it shift, and a list that held no
string reads as empty. The shape's error comes first and its fix makes the key
paths of these checks true. A name that does not resolve is an error whose
message lists what exists, or says there is none, so an agent that edits the
config corrects it in one turn. Every `where` is a key path built with `join_path`
and `item_path`, so a name with a dot is quoted, and a message words its names
and lists with `quoted` and `and_list` of `wio.config.messages`. The checks are
appended to `wio.config.CHECKS`.
"""

from typing import TYPE_CHECKING

from wio.formats.after_ref import (
    InvalidScopedRef,
    SameWorkRef,
    ScopedRef,
    parse_after_ref,
)
from wio.formats.cycles import find_cycles
from wio.formats.git_ref import is_valid_completion_ref
from wio.formats.schema import (
    DEPENDENCIES_ACTION_PREFIX,
    DESCENDANTS_ACTION_PREFIX,
    WORK_ROOT_TOKEN,
)
from wio.formats.wording import and_list, declared, item_path, join_path, quoted
from wio.models.diagnostics import Diagnostic

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from wio.config.checks import CheckInputs
    from wio.models.config import Config

# The prefixes of an `invalidated_by` entry that name an action of a related Work.
_PREFIXES = (DESCENDANTS_ACTION_PREFIX, DEPENDENCIES_ACTION_PREFIX)

_NEEDS = "a result list needs at least one result and no duplicate;"


def check_stage_references(config: Config, inputs: CheckInputs) -> Iterable[Diagnostic]:
    """Check the stages of every stage preset and the defaults of the actions.

    Args:
        config: The settings, whose stage presets and default actions are read.
        inputs: Unused; the stage references are read from the `Config` alone.

    Returns:
        An error for a stage or a default action that does not resolve, or a
        stage that repeats in one pipeline, at its key path. An empty list is
        not an error.
    """
    del inputs
    stages = sorted(config.stages)
    for name, pipeline in config.stage_presets.items():
        yield from _pipeline(join_path("stage_presets", name), pipeline, stages)
    yield from _default_actions(config, stages)


def check_stage_roots(config: Config, inputs: CheckInputs) -> Iterable[Diagnostic]:
    """Check that every root a stage selects is a root or `@work`.

    Args:
        config: The settings, whose stages are read.
        inputs: Unused; roots are named in the `Config`, never read from disk.

    Returns:
        An error at `stages.<name>.roots[<i>]` for a root that is neither
        declared nor `@work`, naming it and listing the declared roots and
        `@work`. A stage without `roots` is not judged.
    """
    del inputs
    known = [*sorted(config.roots), WORK_ROOT_TOKEN]
    for name, stage in config.stages.items():
        where = join_path(join_path("stages", name), "roots")
        for index, root in enumerate(stage.roots or ()):
            if root not in known:
                message = f"unknown root `{root}`. {_known('roots', known)}"
                yield _error(item_path(where, index), message)


def check_actions(config: Config, inputs: CheckInputs) -> Iterable[Diagnostic]:
    """Check that `after` and `invalidated_by` name declared actions.

    Args:
        config: The settings, whose actions are read.
        inputs: Unused; an action is judged against the other actions alone.

    Returns:
        An error for an `after` entry that is not a declared action, is on
        demand, or is an invalid `@dependencies:<action>` /
        `@descendants:<action>` reference, one for each same-Work cycle of
        `after`, and one for an `invalidated_by` entry that names no declared
        action, also behind `@descendants:` and `@dependencies:`. A note for
        any other `@` entry of `invalidated_by`.
    """
    del inputs
    declared = sorted(config.actions)
    for name, action in config.actions.items():
        where = join_path("actions", name)
        yield from _after(join_path(where, "after"), action.after, config)
        yield from _invalidated_by(
            join_path(where, "invalidated_by"), action.invalidated_by, declared
        )
        yield from _completion_ref(
            join_path(where, "completion_ref"), action.completion_ref
        )
    yield from _cycles(config)


def check_gate_results(config: Config, inputs: CheckInputs) -> Iterable[Diagnostic]:
    """Check that `gates.results` is a vocabulary a gate can decide with.

    Args:
        config: The settings, whose `gates` table is read.
        inputs: Unused; the vocabulary is judged from the list itself.

    Returns:
        An error at `gates.results` when the list is empty or repeats a result.
    """
    del inputs
    results = config.gates.results
    repeated = sorted({item for item in results if results.count(item) > 1})
    if not results:
        yield _error("gates.results", f"{_NEEDS} this list is empty.")
    elif repeated:
        verb = "repeat" if len(repeated) > 1 else "repeats"
        yield _error("gates.results", f"{_NEEDS} {quoted(repeated)} {verb}.")


def _error(where: str, message: str) -> Diagnostic:
    """Build an error."""
    return Diagnostic("error", where, message)


def _known(kind: str, names: Sequence[str]) -> str:
    """List what exists, or say that nothing does."""
    return declared(f"Declared {kind}", f"No {kind} are declared.", names)


def _pipeline(
    where: str, names: Sequence[str], stages: Sequence[str]
) -> Iterable[Diagnostic]:
    """Check the stages of one pipeline."""
    seen: set[str] = set()
    for index, name in enumerate(names):
        at = item_path(where, index)
        if name not in stages:
            yield _error(at, f"unknown stage `{name}`. {_known('stages', stages)}")
        elif name in seen:
            yield _error(at, f"stage `{name}` repeats; a pipeline lists a stage once.")
        seen.add(name)


def _default_actions(config: Config, stages: Sequence[str]) -> Iterable[Diagnostic]:
    """Check `works.defaults.actions`."""
    presets = sorted(config.stage_presets)
    actions = sorted(config.actions)
    for name, value in config.works.defaults.actions.items():
        where = join_path("works.defaults.actions", name)
        if name not in actions:
            yield _error(
                where,
                f"`{name}` is not a declared action. {_known('actions', actions)}",
            )
        if not isinstance(value, str):
            yield from _pipeline(where, value, stages)
        elif value not in presets:
            yield _error(
                where,
                f"`{value}` is not a stage preset; a string is a stage preset id. "
                f"{_known('stage presets', presets)}",
            )


def _completion_ref(where: str, ref: str | None) -> Iterable[Diagnostic]:
    """Check that `completion_ref`, when set, is a valid ref under `refs/`."""
    if ref is not None and not is_valid_completion_ref(ref):
        yield _error(
            where,
            f"`{ref}` is not a valid fully qualified git ref under `refs/`; "
            "use an exact ref name such as `refs/remotes/origin/main`.",
        )


def _after(where: str, entries: Sequence[str], config: Config) -> Iterable[Diagnostic]:
    """Check the `after` entries of one action."""
    actions = sorted(config.actions)
    for index, entry in enumerate(entries):
        found = _check_after_entry(item_path(where, index), entry, config, actions)
        if found is not None:
            yield found


def _check_after_entry(
    at: str, entry: str, config: Config, actions: Sequence[str]
) -> Diagnostic | None:
    """Validate one `after` entry against declared actions and scope syntax."""
    match parse_after_ref(entry):
        case SameWorkRef(action) if action not in config.actions:
            return _error(
                at, f"unknown action `{action}`. {_known('actions', actions)}"
            )
        case SameWorkRef(action) if (
            config.actions[action].on_demand
            and config.actions[action].completion_ref is None
        ):
            return _error(at, f"`{action}` is on demand, so nothing comes after it.")
        case ScopedRef(action=action) if action not in config.actions:
            return _error(
                at,
                f"unknown action `{action}` in `{entry}`. {_known('actions', actions)}",
            )
        case InvalidScopedRef(raw):
            return _error(
                at,
                f"invalid scoped reference `{raw}`; expected "
                "`@dependencies:<action>` or `@descendants:<action>`.",
            )
        case _:
            return None


def _invalidated_by(
    where: str, entries: Sequence[str], declared: Sequence[str]
) -> Iterable[Diagnostic]:
    """Check the `invalidated_by` entries of one action."""
    for index, entry in enumerate(entries):
        found = _invalidating(item_path(where, index), entry, declared)
        if found is not None:
            yield found


def _invalidating(at: str, entry: str, declared: Sequence[str]) -> Diagnostic | None:
    """Judge one `invalidated_by` entry."""
    prefix = next((p for p in _PREFIXES if entry.startswith(p)), "")
    if entry.startswith("@") and not prefix:
        return Diagnostic("note", at, f"`{entry}` is reserved for v0.2 and ignored.")
    name = entry.removeprefix(prefix)
    if name in declared:
        return None
    return _error(
        at, f"unknown action `{name or entry}`. {_known('actions', declared)}"
    )


def _same_work_after(entries: Sequence[str]) -> tuple[str, ...]:
    """Return only the same-Work action names from `entries`."""
    return tuple(
        ref.action
        for entry in entries
        if isinstance(ref := parse_after_ref(entry), SameWorkRef)
    )


def _cycles(config: Config) -> Iterable[Diagnostic]:
    """Report each cycle of same-Work `after` entries once."""
    graph = {
        name: _same_work_after(action.after) for name, action in config.actions.items()
    }
    for cycle in find_cycles(graph):
        where = join_path(join_path("actions", cycle[0]), "after")
        names = and_list([f"`{name}`" for name in cycle])
        phrase = "come after one another" if len(cycle) > 1 else "comes after itself"
        yield _error(where, f"{names} {phrase}; `after` has no cycle.")
