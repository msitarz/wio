# SPDX-License-Identifier: Apache-2.0
"""Validate fully qualified git ref names for `[actions.<name>].completion_ref`."""

_FORBIDDEN_CHARS = frozenset(" ~^:?*[\\")
_FORBIDDEN_SEQUENCES = ("//", "..", "@{")


def is_valid_completion_ref(ref: str) -> bool:
    """Tell whether `ref` is a valid fully qualified git ref under `refs/`.

    Accepts exact ref names under `refs/` that satisfy git's ref-format rules.
    Rejects shorthand names, wildcard patterns, object IDs, and revision
    expressions.

    Args:
        ref: The candidate ref string from configuration.

    Returns:
        `True` when `ref` is a valid exact ref name under `refs/`.
    """
    if not ref.startswith("refs/") or ref.endswith(("/", ".")):
        return False
    if _has_forbidden_syntax(ref):
        return False
    components = ref.split("/")[1:]
    return bool(components) and all(_valid_component(part) for part in components)


def _has_forbidden_syntax(ref: str) -> bool:
    """Tell whether `ref` contains forbidden characters or sequences."""
    if any(seq in ref for seq in _FORBIDDEN_SEQUENCES):
        return True
    return any(_is_forbidden_char(ch) for ch in ref)


def _is_forbidden_char(ch: str) -> bool:
    """Tell whether `ch` is a control character or forbidden git ref character."""
    code = ord(ch)
    return code < 0x20 or code == 0x7F or ch in _FORBIDDEN_CHARS


def _valid_component(component: str) -> bool:
    """Tell whether one slash-separated ref component is valid."""
    return (
        bool(component)
        and component != "@"
        and not component.startswith(".")
        and not component.endswith(".lock")
    )
