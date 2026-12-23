# SPDX-License-Identifier: Apache-2.0
"""Resolve the harness session represented by the configured environment variables.

The result supplies the session fields of an event envelope. The active
harness can be ambiguous in nested runs because both harnesses leave their
variables in the environment.
"""

from dataclasses import dataclass
from itertools import chain
from typing import TYPE_CHECKING

from wio.models.frozen import freeze

if TYPE_CHECKING:
    from collections.abc import Mapping

    from wio.env.ports import Environment
    from wio.io.ports import Stdio
    from wio.models.config import Harness, Log


_PREFERENCE_VARIABLE = "WIO_PREFER_HARNESS"


@dataclass(frozen=True)
class SessionIdentity:
    """The harness and session fields available for an event envelope.

    Attributes:
        harness: The selected harness, if the matches resolve.
        session: The selected harness's first set session value, if selected.
        parent: The first set parent value if it differs from the session.
        root: The first set root value if it differs from the session.
        matches: Matching harness names in config order.
        ids: Set values by variable name, in first occurrence order.
    """

    harness: str | None
    session: str | None
    parent: str | None
    root: str | None
    matches: tuple[str, ...]
    ids: Mapping[str, str]


def identify(
    harnesses: Mapping[str, Harness],
    prefer_harness: tuple[str, ...],
    log: Log,
    environment: Environment,
    stdio: Stdio,
) -> SessionIdentity:
    """Identify the current harness session from the configured variables.

    Matching and field selection use presence, including empty strings.
    WIO_PREFER_HARNESS controls preference and also supplies its original
    value wherever it is configured as an id.

    Args:
        harnesses: Effective harness definitions keyed by name.
        prefer_harness: Configured harness preference order for nested runs.
        log: Effective event-log settings supplying extra recorded variables.
        environment: Source for configured variables and WIO_PREFER_HARNESS.
        stdio: Streams whose standard error receives warnings about unknown
            names in the preference override.

    Returns:
        Session fields for the sole match or the first preferred match,
        with all matches and set ids retained even when no harness resolves.
    """
    override = environment.get(_PREFERENCE_VARIABLE)
    ids = freeze(_read_ids(harnesses, log, environment, override))
    preference = _preference(harnesses, prefer_harness, override, stdio)
    matches = tuple(
        name
        for name, harness in harnesses.items()
        if any(variable in ids for variable in harness.session)
    )
    selected = _choose_harness(matches, preference)
    if selected is None:
        return SessionIdentity(None, None, None, None, matches, ids)
    session, parent, root = _session_fields(harnesses[selected], ids)
    return SessionIdentity(selected, session, parent, root, matches, ids)


def _read_ids(
    harnesses: Mapping[str, Harness],
    log: Log,
    environment: Environment,
    override: str | None,
) -> dict[str, str]:
    """Read configured id variables and all set `WIO_*` variables in order."""
    mapped = chain.from_iterable(
        harness.session + harness.parent + harness.root
        for harness in harnesses.values()
    )
    names = dict.fromkeys(chain(mapped, log.record_env_vars))
    ids: dict[str, str] = {}
    for name in names:
        value = override if name == _PREFERENCE_VARIABLE else environment.get(name)
        if value is not None:
            ids[name] = value
    for name, value in sorted(environment.with_prefix("WIO_").items()):
        ids.setdefault(name, value)
    return ids


def _preference(
    harnesses: Mapping[str, Harness],
    prefer_harness: tuple[str, ...],
    override: str | None,
    stdio: Stdio,
) -> tuple[str, ...]:
    """Choose the preference used to resolve several matches."""
    value = (override or "").strip()
    if value == "none":
        return ()
    names = tuple(filter(None, map(str.strip, value.split(","))))
    if not names:
        return prefer_harness
    known: list[str] = []
    for name in names:
        if name in harnesses:
            known.append(name)
        else:
            stdio.stderr.write(
                f"warning: {_PREFERENCE_VARIABLE} names unknown harness {name!r}\n"
            )
    return tuple(known)


def _choose_harness(
    matches: tuple[str, ...], preference: tuple[str, ...]
) -> str | None:
    """Resolve the selected harness from its matches and preference."""
    if len(matches) == 1:
        return matches[0]
    return next((name for name in preference if name in matches), None)


def _distinct_id(
    variables: tuple[str, ...], ids: Mapping[str, str], session: str
) -> str | None:
    """Return the first set value in `variables` when it differs from `session`."""
    value = next((ids[name] for name in variables if name in ids), None)
    return value if value != session else None


def _session_fields(
    harness: Harness, ids: Mapping[str, str]
) -> tuple[str | None, str | None, str | None]:
    """Derive the first set session and any distinct first set parent and root."""
    session = next(ids[name] for name in harness.session if name in ids)
    parent = _distinct_id(harness.parent, ids, session)
    root = _distinct_id(harness.root, ids, session)
    return session, parent, root
