# SPDX-License-Identifier: Apache-2.0
"""The hierarchy and the dependency graph of the Works of a project."""

from collections import defaultdict, deque
from dataclasses import dataclass
from typing import TYPE_CHECKING

from wio.contracts.roots import DESCENDANTS
from wio.models.diagnostics import Diagnostic, order_diagnostics
from wio.models.frozen import freeze

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from pathlib import Path

    from wio.models.config import HierarchyMode
    from wio.models.works import Work

_LISTED = "listed in depends_on"
_CHILD = "a parent waits for its child"
type _Graph = Mapping[Path, Mapping[Path, str]]
"""The edges out of each Work by path, each with its kind, sorted by path."""


@dataclass(frozen=True)
class Hierarchy:
    """The relations between the Works that discovery found."""

    works: tuple[Work, ...]
    parent: frozendict[Path, Work | None]
    children: frozendict[Path, tuple[Work, ...]]
    ancestors: frozendict[Path, tuple[Work, ...]]
    descendants: frozendict[Path, tuple[Work, ...]]
    roots: frozendict[Path, tuple[str, ...]]
    dependencies: frozendict[Path, tuple[str, ...]]
    dependents: frozendict[Path, tuple[Work, ...]]
    diagnostics: tuple[Diagnostic, ...]


def build_hierarchy(
    works: Sequence[Work],
    mode: HierarchyMode,
    *,
    check_unknown_dependencies: bool = True,
) -> Hierarchy:
    """Build the hierarchy and check the dependency graph of some Works.

    Args:
        works: Active Works discovered from the working tree.
        mode: Hierarchy mode (`"nesting"` or `"flat"`).
        check_unknown_dependencies: Whether to emit missing-Work diagnostics for
            `depends_on` ids absent from `works`. Defaults to `True`; `check_works`
            sets `False` so it can validate absent ids against retired history.

    Returns:
        The resolved hierarchy, dependency edges, and graph diagnostics.
    """
    ordered = tuple(sorted(works, key=lambda work: str(work.path)))
    relatives = _relatives(ordered, mode)
    edges = _listed_edges(ordered)
    diagnostics = _graph_errors(
        ordered, relatives, check_unknown=check_unknown_dependencies
    )
    return Hierarchy(
        works=ordered,
        parent=freeze(relatives.parent),
        children=freeze(relatives.children),
        ancestors=freeze(relatives.ancestors),
        descendants=freeze(relatives.descendants),
        roots=freeze(_resolve_roots(ordered, relatives.children)),
        dependencies=freeze(edges.dependencies),
        dependents=freeze(edges.dependents),
        diagnostics=order_diagnostics(diagnostics),
    )


@dataclass(frozen=True)
class _Relatives:
    """The relations that the layout gives, before roots and edges use them."""

    parent: Mapping[Path, Work | None]
    children: Mapping[Path, tuple[Work, ...]]
    ancestors: Mapping[Path, tuple[Work, ...]]
    descendants: Mapping[Path, tuple[Work, ...]]


def parent_of(path: Path, works: Sequence[Work], mode: HierarchyMode) -> Work | None:
    """Find the Work that would be the parent of a file.

    It is the rule that `build_hierarchy` applies to every Work, for a file that
    may not be a Work yet, such as the one that `wio contracts new` is about to
    write, whether its place came from `--parent` or from `--path`.

    Args:
        path: The file, relative to the repository root.
        works: The Works that exist.
        mode: The hierarchy mode of the config.

    Returns:
        The Work of the nearest directory above the file's own that holds a Work,
        or `None` when none does, and always under `flat`.
    """
    above = _above(path, _homes(works, mode))
    return above[0] if above else None


def _homes(works: Sequence[Work], mode: HierarchyMode) -> dict[Path, Work]:
    """Map each directory that holds a Work to the Work."""
    return {work.path.parent: work for work in works} if mode == "nesting" else {}


def _above(path: Path, homes: Mapping[Path, Work]) -> tuple[Work, ...]:
    """Find the Works whose directory is above a file's own, nearest first."""
    return tuple(homes[d] for d in path.parent.parents if d in homes)


def _relatives(works: Sequence[Work], mode: HierarchyMode) -> _Relatives:
    """Derive the parent, children, ancestors and descendants from the paths."""
    homes = _homes(works, mode)
    ancestors = {work.path: _above(work.path, homes) for work in works}
    children = _grouped(works, lambda work: ancestors[work.path][:1])
    descendants = _grouped(works, lambda work: ancestors[work.path])
    return _Relatives(
        parent={path: above[0] if above else None for path, above in ancestors.items()},
        children=children,
        ancestors=ancestors,
        descendants=descendants,
    )


def _grouped(
    works: Sequence[Work], owners: Callable[[Work], Sequence[Work]]
) -> dict[Path, tuple[Work, ...]]:
    """Collect, for each Work, the Works that name it as an owner."""
    found: dict[Path, list[Work]] = {work.path: [] for work in works}
    for work in works:
        for owner in owners(work):
            found[owner.path].append(work)
    return {path: tuple(members) for path, members in found.items()}


def _resolve_roots(
    works: Sequence[Work], children: Mapping[Path, tuple[Work, ...]]
) -> dict[Path, tuple[str, ...]]:
    """Resolve `@descendants` in the roots of each Work through its children."""
    resolved: dict[Path, tuple[str, ...]] = {}
    for work in works:
        _roots_of(work, children, resolved)
    return resolved


def _roots_of(
    work: Work,
    children: Mapping[Path, tuple[Work, ...]],
    resolved: dict[Path, tuple[str, ...]],
) -> tuple[str, ...]:
    """Resolve the roots of one Work, and of its children as needed."""
    if work.path not in resolved:
        kids = children[work.path] if DESCENDANTS in work.roots else ()
        names = {root for root in work.roots if root != DESCENDANTS}
        names.update(*(_roots_of(kid, children, resolved) for kid in kids))
        resolved[work.path] = tuple(sorted(names))
    return resolved[work.path]


@dataclass(frozen=True)
class _Edges:
    """The edges that `depends_on` lists, from both ends."""

    dependencies: Mapping[Path, tuple[str, ...]]
    dependents: Mapping[Path, tuple[Work, ...]]


def _listed_edges(works: Sequence[Work]) -> _Edges:
    """Read the dependencies and the dependents from the listed ids."""
    listing: dict[str, list[Work]] = defaultdict(list)
    for work in works:
        for dependency in dict.fromkeys(work.depends_on):
            listing[dependency].append(work)
    return _Edges(
        dependencies={work.path: work.depends_on for work in works},
        dependents={work.path: tuple(listing[work.id]) for work in works},
    )


def _graph_errors(
    works: Sequence[Work],
    relatives: _Relatives,
    *,
    check_unknown: bool = True,
) -> list[Diagnostic]:
    """Find the unknown ids and the dependency cycles of the graph."""
    known = {work.id for work in works}
    unknown = (
        [
            Diagnostic(
                "error", work.path.as_posix(), f"The dependency `{id_}` is not a Work"
            )
            for work in works
            for id_ in dict.fromkeys(work.depends_on)
            if id_ not in known
        ]
        if check_unknown
        else []
    )
    return [*unknown, *_cycle_errors(works, relatives.children)]


def _cycle_errors(
    works: Sequence[Work], children: Mapping[Path, tuple[Work, ...]]
) -> list[Diagnostic]:
    """Report each group of Works that wait on each other, once."""
    graph = _graph(works, children)
    names = {work.path: work.id for work in works}
    return [
        Diagnostic("error", start.as_posix(), _cycle_message(start, graph, names))
        for start in _cycle_starts(graph)
    ]


def _cycle_starts(graph: _Graph) -> list[Path]:
    """Find the first Work of each group of Works that wait on each other."""
    reach = {path: _reach(path, graph) for path in graph}
    return [
        path
        for path in sorted(graph, key=str)
        if path in reach[path] and _is_first(path, reach)
    ]


def _is_first(path: Path, reach: Mapping[Path, set[Path]]) -> bool:
    """Tell whether a Work on a cycle has the smallest path of its group."""
    return all(str(path) <= str(node) for node in reach[path] if path in reach[node])


def _graph(works: Sequence[Work], children: Mapping[Path, tuple[Work, ...]]) -> _Graph:
    """Build the edges of the graph."""
    paths: dict[str, list[Path]] = defaultdict(list)
    for work in works:
        paths[work.id].append(work.path)
    graph: dict[Path, dict[Path, str]] = {}
    for work in works:
        out = {child.path: _CHILD for child in children[work.path]}
        for dependency in work.depends_on:
            out.update(dict.fromkeys(paths.get(dependency, ()), _LISTED))
        graph[work.path] = dict(sorted(out.items(), key=lambda edge: str(edge[0])))
    return graph


def _reach(start: Path, graph: _Graph) -> set[Path]:
    """Find the Works that a Work waits for, through any number of edges."""
    found: set[Path] = set()
    frontier = set(graph[start])
    while frontier:
        found |= frontier
        frontier = {after for node in frontier for after in graph[node]} - found
    return found


def _cycle_message(start: Path, graph: _Graph, names: Mapping[Path, str]) -> str:
    """Write the shortest cycle through a Work."""
    distance = _distances(start, graph)
    remaining = 1 + min(distance[node] for node in graph[start] if node in distance)
    current, steps = start, [names[start]]
    while remaining:
        remaining -= 1
        step = min((n for n in graph[current] if distance.get(n) == remaining), key=str)
        steps.append(f"{names[step]} ({graph[current][step]})")
        current = step
    return "Dependency cycle: " + " → ".join(steps)


def _distances(target: Path, graph: _Graph) -> dict[Path, int]:
    """Count the edges from each Work to a Work that can reach it."""
    waiting = _waiting(graph)
    distance = {target: 0}
    queue = deque([target])
    while queue:
        node = queue.popleft()
        for source in waiting[node]:
            if source not in distance:
                distance[source] = distance[node] + 1
                queue.append(source)
    return distance


def _waiting(graph: _Graph) -> dict[Path, list[Path]]:
    """Turn the edges around."""
    waiting: dict[Path, list[Path]] = defaultdict(list)
    for source, out in graph.items():
        for node in out:
            waiting[node].append(source)
    return waiting
