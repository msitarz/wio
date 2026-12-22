# SPDX-License-Identifier: Apache-2.0
"""Check that multi-value `Literal[...]` annotations are not duplicated inline.

Walks Python source and stub files with `ast` and reports two violations:
1. An inline `Literal[...]` (outside a `type ... = ...` declaration) whose
   value set matches an existing `type <Name> = Literal[...]` alias.
2. An inline `Literal[...]` with two or more values repeated more than once
   across the scanned tree without a shared `type` alias.
"""

import ast
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from collections.abc import Sequence

type Scalar = str | int | bool | bytes | None
"""A constant value allowed inside a `Literal[...]` annotation."""

type LiteralAtom = tuple[str, Scalar]
"""A type-tagged constant so `True` and `1` stay distinct."""

type LiteralKey = frozenset[LiteralAtom]
"""Canonical order-independent key for a multi-value `Literal[...]`."""


@dataclass(frozen=True)
class _AliasDecl:
    """One `type <name> = Literal[...]` declaration found in a file."""

    name: str
    key: LiteralKey
    label: str
    line: int


@dataclass(frozen=True)
class _InlineUse:
    """One multi-value `Literal[...]` used outside a `type` alias."""

    key: LiteralKey
    label: str
    line: int
    col: int


def _scan(
    node: ast.AST,
    label: str,
    aliases: list[_AliasDecl],
    inlines: list[_InlineUse],
) -> None:
    """Walk `node`, recording `Literal` aliases and inline uses outside aliases."""
    match node:
        case ast.TypeAlias(name=ast.Name(id=name), value=ast.Subscript() as sub):
            key = _literal_key(sub)
            if key is not None:
                aliases.append(_AliasDecl(name, key, label, node.lineno))
            return
        case ast.TypeAlias():
            return
        case ast.Subscript() as sub:
            key = _literal_key(sub)
            if key is not None:
                inlines.append(_InlineUse(key, label, sub.lineno, sub.col_offset))
        case _:
            pass
    for child in ast.iter_child_nodes(node):
        _scan(child, label, aliases, inlines)


def _is_literal_name(node: ast.expr) -> bool:
    """Return whether `node` names `Literal` or `<mod>.Literal`."""
    match node:
        case ast.Name(id="Literal") | ast.Attribute(attr="Literal"):
            return True
        case _:
            return False


def _constant_atom(node: ast.expr) -> LiteralAtom | None:
    """Extract a type-tagged scalar constant from a `Literal` argument node."""
    match node:
        case ast.Constant(value=value) if isinstance(
            value, (str, int, bool, bytes, type(None))
        ):
            return (type(value).__name__, value)
        case ast.UnaryOp(op=ast.USub(), operand=ast.Constant(value=int() as value)) if (
            not isinstance(value, bool)
        ):
            return ("int", -value)
        case _:
            return None


def _literal_atoms(elements: Sequence[ast.expr]) -> LiteralKey | None:
    """Convert `Literal` slice nodes to a key when all are scalar constants."""
    atoms: set[LiteralAtom] = set()
    for item in elements:
        atom = _constant_atom(item)
        if atom is None:
            return None
        atoms.add(atom)
    return frozenset(atoms) if len(atoms) >= 2 else None


def _literal_key(node: ast.Subscript) -> LiteralKey | None:
    """Return the canonical key of a multi-value `Literal[...]`, or `None`."""
    if not _is_literal_name(node.value):
        return None
    elements = node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
    return _literal_atoms(elements)


def _format_literal(key: LiteralKey) -> str:
    """Format a canonical `LiteralKey` deterministically for diagnostics."""
    ordered = sorted(key, key=lambda atom: (atom[0], repr(atom[1])))
    rendered = ", ".join(repr(value) for _, value in ordered)
    return f"Literal[{rendered}]"


def _collect_files(targets: Sequence[Path]) -> list[Path]:
    """Expand file and directory targets into sorted `.py` and `.pyi` paths."""
    found: set[Path] = set()
    for target in targets:
        if target.is_dir():
            found.update(target.rglob("*.py"))
            found.update(target.rglob("*.pyi"))
        elif target.suffix in {".py", ".pyi"}:
            found.add(target)
    return sorted(found)


def _display_path(path: Path, root: Path | None) -> str:
    """Format `path` relative to `root` when possible, using POSIX separators."""
    if root is not None:
        try:
            return path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            pass
    return path.as_posix()


def _alias_summary(decls: Sequence[_AliasDecl]) -> str:
    """Summarize unique alias names and their primary definition locations."""
    first_by_name: dict[str, _AliasDecl] = {}
    for decl in sorted(decls, key=lambda item: (item.name, item.label, item.line)):
        first_by_name.setdefault(decl.name, decl)
    return ", ".join(
        f"`{decl.name}` ({decl.label}:{decl.line})" for decl in first_by_name.values()
    )


def _format_alias_match(use: _InlineUse, decls: Sequence[_AliasDecl]) -> str:
    """Format a diagnostic for an inline `Literal` matching a `type` alias."""
    summary = _alias_summary(decls)
    return (
        f"{use.label}:{use.line}: inline `{_format_literal(use.key)}` "
        f"duplicates type alias {summary}; reuse the alias"
    )


def _format_duplicate(use: _InlineUse, group: Sequence[_InlineUse]) -> str:
    """Format a diagnostic for one occurrence of a repeated inline `Literal`."""
    others = ", ".join(f"{peer.label}:{peer.line}" for peer in group if peer != use)
    return (
        f"{use.label}:{use.line}: inline `{_format_literal(use.key)}` is "
        f"repeated (also at {others}); extract a named `type` alias"
    )


def _duplicate_findings(
    unmatched: dict[LiteralKey, list[_InlineUse]],
) -> list[tuple[str, int, int, str]]:
    """Build diagnostics for inline `Literal`s that repeat without a `type` alias."""
    return [
        (use.label, use.line, use.col, _format_duplicate(use, group))
        for group in unmatched.values()
        if len(group) >= 2
        for use in group
    ]


def _find_violations(
    aliases: Sequence[_AliasDecl], inlines: Sequence[_InlineUse]
) -> list[str]:
    """Report inline `Literal`s matching existing aliases or repeated inline."""
    aliases_by_key: dict[LiteralKey, list[_AliasDecl]] = defaultdict(list)
    for decl in aliases:
        aliases_by_key[decl.key].append(decl)

    unmatched: dict[LiteralKey, list[_InlineUse]] = defaultdict(list)
    findings: list[tuple[str, int, int, str]] = []
    for use in sorted(inlines, key=lambda item: (item.label, item.line, item.col)):
        if use.key in aliases_by_key:
            message = _format_alias_match(use, aliases_by_key[use.key])
            findings.append((use.label, use.line, use.col, message))
        else:
            unmatched[use.key].append(use)

    findings.extend(_duplicate_findings(unmatched))
    findings.sort()
    return [message for _, _, _, message in findings]


def check_paths(targets: Sequence[Path], *, root: Path | None = None) -> list[str]:
    """Scan Python files under `targets` for duplicated inline `Literal` types.

    Args:
        targets: Files or directories to scan for `.py` and `.pyi` files.
        root: Optional base directory used to format diagnostic file paths.

    Returns:
        Sorted diagnostic messages; empty when no inline `Literal` duplicates
        an alias or repeats across the scanned files.
    """
    aliases: list[_AliasDecl] = []
    inlines: list[_InlineUse] = []
    for path in _collect_files(targets):
        label = _display_path(path, root)
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=label)
        _scan(tree, label, aliases, inlines)
    return _find_violations(aliases, inlines)


def main(argv: Sequence[str] | None = None) -> Literal[0, 1]:
    """Run the inline `Literal` duplication check from the command line.

    Args:
        argv: Optional path arguments; defaults to `sys.argv[1:]` or `src/wio`.

    Returns:
        `0` when clean, `1` when one or more violations are printed to stderr.
    """
    args = sys.argv[1:] if argv is None else list(argv)
    targets = [Path(arg) for arg in args] if args else [Path("src/wio")]
    findings = check_paths(targets, root=Path.cwd())
    if findings:
        sys.stderr.writelines(f"{line}\n" for line in findings)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
