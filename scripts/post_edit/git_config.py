# SPDX-License-Identifier: Apache-2.0
"""Strict git-config INI parser, allowlist validators, and canonical renderer."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from scripts.post_edit.fs import has_no_symlink_tail

if TYPE_CHECKING:
    from collections.abc import Sequence

_GIT_SECTION_CHARS = frozenset(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-"
)
_GIT_KEY_START_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")
_GIT_KEY_CHARS = frozenset(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-"
)
_GIT_BOOL_VALUES = frozenset({"true", "false", "yes", "no", "on", "off", "1", "0"})
_GIT_AUTOCRLF_VALUES = frozenset({"true", "false", "input"})
_GIT_GPG_FORMAT_VALUES = frozenset({"openpgp", "x509", "ssh"})
_GIT_REPO_FORMAT_VERSIONS = frozenset({"0", "1"})
_GIT_BRANCH_REBASE_VALUES = frozenset({"true", "false", "merges", "interactive"})
_GIT_ESCAPES = {"n": "\n", "t": "\t", "b": "\b", '"': '"', "\\": "\\"}
_GIT_SAFE_NAME_RE = re.compile(r"\A[A-Za-z0-9._-]+\Z")
_GIT_SAFE_BRANCH_SUB_RE = re.compile(r"\A[A-Za-z0-9._/-]+\Z")
_GIT_SAFE_REF_RE = re.compile(r"\A[A-Za-z0-9_.*:/-]+\Z")
_GIT_SAFE_REFSPEC_RE = re.compile(r"\A\+?[A-Za-z0-9_.*:/-]+\Z")
_GIT_SAFE_REMOTE_PREFIXES = ("https://", "http://", "ssh://", "git://", "git@")
_GIT_MAIN_CORE_BOOL_KEYS = frozenset(
    {
        "filemode",
        "bare",
        "logallrefupdates",
        "ignorecase",
        "precomposeunicode",
        "sparsecheckout",
        "sparsecheckoutcone",
    }
)


@dataclass(frozen=True)
class GitConfigEntry:
    """Parsed setting entry from a git config file.

    Attributes:
        section: Lowercased section name.
        subsection: Optional subsection string, or `None`.
        key: Lowercased variable key name.
        raw_key: Original variable key spelling for canonical rewriting.
        value: Decoded variable value, or `None` for bare boolean keys.
    """

    section: str
    subsection: str | None
    key: str
    raw_key: str
    value: str | None


def _is_control_char(ch: str) -> bool:
    """Tell whether `ch` is an ASCII control character or DEL.

    Args:
        ch: Single character string.

    Returns:
        `True` for code points `< 32` or `127`.
    """
    code = ord(ch)
    return code < 32 or code == 127


def _skip_horiz_ws(text: str, pos: int) -> int:
    """Advance past spaces and horizontal tabs.

    Args:
        text: Raw git config text.
        pos: Current character offset.

    Returns:
        First offset at non-horizontal-whitespace or EOF.
    """
    while pos < len(text) and text[pos] in " \t":
        pos += 1
    return pos


def _consume_comment_line(text: str, pos: int) -> int:
    """Advance to the start of the line following a comment or EOF.

    Args:
        text: Raw git config text.
        pos: Offset at `#` or `;`.

    Returns:
        Offset after the terminating newline, or `len(text)`.
    """
    nl = text.find("\n", pos)
    return len(text) if nl == -1 else nl + 1


def _skip_git_ws_and_comments(text: str, pos: int) -> int:
    """Advance past git config whitespace and `#`/`;` comment lines.

    Args:
        text: Raw git config text.
        pos: Current character offset.

    Returns:
        Next offset at non-whitespace, non-comment content or EOF.
    """
    while pos < len(text):
        ch = text[pos]
        if ch in " \t\r\n":
            pos += 1
        elif ch in "#;":
            pos = _consume_comment_line(text, pos)
        else:
            break
    return pos


def _consume_eol(text: str, pos: int) -> int:
    """Consume an optional CR+LF or LF line ending at `pos`.

    Args:
        text: Raw git config text.
        pos: Current character offset.

    Returns:
        Offset after the line ending, or `pos` at EOF.

    Raises:
        ValueError: When trailing characters appear before end of line.
    """
    if pos >= len(text):
        return pos
    if text[pos] == "\r" and pos + 1 < len(text) and text[pos + 1] == "\n":
        return pos + 2
    if text[pos] == "\n":
        return pos + 1
    msg = "unexpected trailing characters"
    raise ValueError(msg)


def _subsection_escape(text: str, pos: int) -> tuple[str, int]:
    """Decode one backslash escape inside a double-quoted git subsection.

    Args:
        text: Raw git config text.
        pos: Offset of the backslash character.

    Returns:
        `(decoded_char, next_offset)`.

    Raises:
        ValueError: When the escape reaches EOF or yields a control character.
    """
    nxt = pos + 1
    if nxt >= len(text) or _is_control_char(text[nxt]):
        msg = "invalid escape in subsection"
        raise ValueError(msg)
    return text[nxt], nxt + 1


def _parse_git_subsection(text: str, pos: int) -> tuple[str, int]:
    """Parse a double-quoted git config subsection name starting at `pos`.

    Args:
        text: Raw git config text.
        pos: Offset of the opening `"`.

    Returns:
        Decoded `(subsection, next_offset)` tuple.

    Raises:
        ValueError: On unclosed quotes, control characters, or bad escapes.
    """
    pos += 1
    chars: list[str] = []
    while pos < len(text):
        ch = text[pos]
        if ch == '"':
            return "".join(chars), pos + 1
        if _is_control_char(ch):
            msg = "control character in subsection"
            raise ValueError(msg)
        if ch == "\\":
            escaped, pos = _subsection_escape(text, pos)
            chars.append(escaped)
            continue
        chars.append(ch)
        pos += 1
    msg = "unclosed subsection"
    raise ValueError(msg)


def _finish_section_header(
    text: str, pos: int, raw: str, *, had_ws: bool
) -> tuple[str, str | None, int]:
    """Resolve optional subsection forms following a section identifier.

    Args:
        text: Raw git config text.
        pos: Offset after the unquoted section token and whitespace.
        raw: Unquoted section token possibly containing deprecated `.`.
        had_ws: Whether horizontal whitespace separated `raw` from `pos`.

    Returns:
        `(section, subsection, offset_at_closing_bracket)`.

    Raises:
        ValueError: On mixed subsection syntax or invalid header whitespace.
    """
    has_quote = pos < len(text) and text[pos] == '"'
    match ("." in raw, has_quote, had_ws):
        case (True, False, False):
            sec, sub = raw.split(".", 1)
            return sec.lower(), sub.lower(), pos
        case (False, True, True):
            sub, pos = _parse_git_subsection(text, pos)
            return raw.lower(), sub, pos
        case (False, False, False):
            return raw.lower(), None, pos
        case _:
            msg = "invalid section header syntax"
            raise ValueError(msg)


def _parse_git_section(text: str, pos: int) -> tuple[str, str | None, int]:
    """Parse a `[section]` or `[section "subsection"]` header at `pos`.

    Args:
        text: Raw git config text.
        pos: Offset of the opening `[`.

    Returns:
        `(section, subsection, next_offset)` with lowercased `section`.

    Raises:
        ValueError: When the section header syntax is invalid.
    """
    start = pos + 1
    pos = start
    while pos < len(text) and text[pos] in _GIT_SECTION_CHARS:
        pos += 1
    raw = text[start:pos]
    if not raw:
        msg = "empty section header"
        raise ValueError(msg)
    ws_start = pos
    pos = _skip_horiz_ws(text, pos)
    section, subsection, pos = _finish_section_header(
        text, pos, raw, had_ws=pos > ws_start
    )
    if pos >= len(text) or text[pos] != "]":
        msg = "unclosed section header"
        raise ValueError(msg)
    return section, subsection, pos + 1


def _parse_git_key(text: str, pos: int) -> tuple[str, int]:
    """Parse a git config variable name starting at `pos`.

    Args:
        text: Raw git config text.
        pos: Offset of the variable name.

    Returns:
        `(raw_key, next_offset)`.

    Raises:
        ValueError: When `pos` does not start a valid variable name.
    """
    if pos >= len(text) or text[pos] not in _GIT_KEY_START_CHARS:
        msg = "invalid config key"
        raise ValueError(msg)
    start = pos
    while pos < len(text) and text[pos] in _GIT_KEY_CHARS:
        pos += 1
    return text[start:pos], pos


def _read_git_escape(text: str, pos: int) -> tuple[str, int, bool]:
    r"""Decode a backslash escape or line continuation at `pos`.

    Args:
        text: Raw git config text.
        pos: Offset of `\`.

    Returns:
        `(decoded_text, next_offset, is_continuation)`.

    Raises:
        ValueError: On a dangling or unknown escape sequence.
    """
    if pos + 1 >= len(text):
        msg = "dangling backslash"
        raise ValueError(msg)
    nxt = text[pos + 1]
    if nxt == "\n":
        return "", pos + 2, True
    if nxt == "\r" and pos + 2 < len(text) and text[pos + 2] == "\n":
        return "", pos + 3, True
    if nxt in _GIT_ESCAPES:
        return _GIT_ESCAPES[nxt], pos + 2, False
    msg = f"invalid escape \\{nxt}"
    raise ValueError(msg)


def _handle_value_terminator(
    text: str, pos: int, ch: str, *, in_quote: bool
) -> tuple[int, bool, bool]:
    """Handle end-of-line or comment terminator while lexing a git config value.

    Args:
        text: Raw git config text.
        pos: Current character offset.
        ch: Current character (newline, `#`, or `;`).
        in_quote: Whether the lexer is inside double quotes.

    Returns:
        `(next_offset, False, True)`.

    Raises:
        ValueError: When a newline occurs inside an unclosed double quote.
    """
    if in_quote:
        msg = "newline inside quoted value"
        raise ValueError(msg)
    nxt = pos + 1 if ch == "\n" else _consume_comment_line(text, pos)
    return nxt, False, True


def _step_git_value(
    text: str, pos: int, *, in_quote: bool, tokens: list[tuple[str, bool]]
) -> tuple[int, bool, bool]:
    """Consume one character or escape in a git config value.

    Args:
        text: Raw git config text.
        pos: Current character offset.
        in_quote: Whether the lexer is inside double quotes.
        tokens: Accumulated `(char, preserved)` pairs.

    Returns:
        `(next_offset, next_in_quote, done)`.

    Raises:
        ValueError: On unescaped newlines inside quotes or invalid escapes.
    """
    ch = text[pos]
    if ch == "\\":
        decoded, nxt_pos, cont = _read_git_escape(text, pos)
        if not cont:
            tokens.append((decoded, True))
        return nxt_pos, in_quote, False
    if ch == '"':
        return pos + 1, not in_quote, False
    if ch == "\n" or (not in_quote and ch in "#;"):
        return _handle_value_terminator(text, pos, ch, in_quote=in_quote)
    tokens.append((ch, in_quote))
    return pos + 1, in_quote, False


def _parse_git_value(text: str, pos: int) -> tuple[str, int]:
    """Parse a git config value from after `=` through end of line or comment.

    Args:
        text: Raw git config text.
        pos: Offset immediately after `=`.

    Returns:
        `(decoded_value, next_offset)`.

    Raises:
        ValueError: On unclosed quotes or invalid escape sequences.
    """
    pos = _skip_horiz_ws(text, pos)
    tokens: list[tuple[str, bool]] = []
    in_quote = False
    while pos < len(text):
        pos, in_quote, done = _step_git_value(
            text, pos, in_quote=in_quote, tokens=tokens
        )
        if done:
            break
    if in_quote:
        msg = "unclosed quote in value"
        raise ValueError(msg)
    while tokens and not tokens[-1][1] and tokens[-1][0] in " \t\r":
        tokens.pop()
    return "".join(char for char, _ in tokens), pos


def _parse_git_entry(
    text: str, pos: int, section: str, subsection: str | None
) -> tuple[GitConfigEntry, int]:
    """Parse one `key` or `key = value` entry under `(section, subsection)`.

    Args:
        text: Raw git config text.
        pos: Offset of the variable name.
        section: Active lowercased section name.
        subsection: Active subsection or `None`.

    Returns:
        `(entry, next_offset)`.

    Raises:
        ValueError: On unexpected tokens between key and `=` or EOL.
    """
    raw_key, pos = _parse_git_key(text, pos)
    pos = _skip_horiz_ws(text, pos)
    if pos >= len(text) or text[pos] in "\r\n#;":
        if pos < len(text) and text[pos] in "#;":
            pos = _consume_comment_line(text, pos)
        else:
            pos = _consume_eol(text, pos)
        entry = GitConfigEntry(section, subsection, raw_key.lower(), raw_key, None)
        return entry, pos
    if text[pos] != "=":
        msg = f"expected '=' after {raw_key}"
        raise ValueError(msg)
    val, pos = _parse_git_value(text, pos + 1)
    return GitConfigEntry(section, subsection, raw_key.lower(), raw_key, val), pos


def _parse_next_config_item(
    text: str, pos: int, section: str | None, subsection: str | None
) -> tuple[str | None, str | None, GitConfigEntry | None, int]:
    """Parse either a section header or one variable entry at `pos`.

    Args:
        text: Raw git config text.
        pos: Non-whitespace, non-comment character offset.
        section: Current lowercased section name, or `None`.
        subsection: Current subsection name, or `None`.

    Returns:
        `(next_section, next_subsection, optional_entry, next_offset)`.

    Raises:
        ValueError: When a variable appears before any section or syntax fails.
    """
    if text[pos] == "[":
        sec, sub, nxt = _parse_git_section(text, pos)
        return sec, sub, None, nxt
    if section is None:
        msg = "key before section header"
        raise ValueError(msg)
    entry, nxt = _parse_git_entry(text, pos, section, subsection)
    return section, subsection, entry, nxt


def parse_git_config(text: str) -> tuple[list[GitConfigEntry], str | None]:
    """Parse git config text into entries without following includes.

    Args:
        text: UTF-8 git config contents.

    Returns:
        `(entries, parse_error)` where `parse_error` is `None` when clean.
    """
    if "\x00" in text:
        return [], "NUL byte in config"
    text = text.removeprefix("\ufeff")
    entries: list[GitConfigEntry] = []
    section: str | None = None
    subsection: str | None = None
    pos = 0
    while (pos := _skip_git_ws_and_comments(text, pos)) < len(text):
        try:
            section, subsection, entry, pos = _parse_next_config_item(
                text, pos, section, subsection
            )
        except ValueError as exc:
            return entries, str(exc)
        if entry is not None:
            entries.append(entry)
    return entries, None


def _is_plain_text_value(value: str | None) -> bool:
    """Tell whether `value` is a non-empty string with no control chars.

    Args:
        value: Decoded config entry value.

    Returns:
        `True` when safe for plain identity fields (`user.name`, `user.email`).
    """
    return (
        bool(value)
        and value is not None
        and not any(_is_control_char(c) for c in value)
    )


def _is_git_bool_value(value: str | None) -> bool:
    """Tell whether `value` is a valid git boolean literal or bare key.

    Args:
        value: Decoded config entry value or `None`.

    Returns:
        `True` for `None` or git boolean spellings.
    """
    return value is None or value.lower() in _GIT_BOOL_VALUES


def _is_safe_name(value: str | None) -> bool:
    """Tell whether `value` is a safe remote or identifier name without slashes.

    Args:
        value: Decoded config identifier.

    Returns:
        `True` when `value` contains only `[A-Za-z0-9._-]` without leading `-`.
    """
    return (
        value is not None
        and not value.startswith("-")
        and bool(_GIT_SAFE_NAME_RE.fullmatch(value))
    )


def _is_safe_branch_sub(value: str | None) -> bool:
    """Tell whether `value` is a safe git branch name without traversal.

    Args:
        value: Decoded subsection or branch name.

    Returns:
        `True` when safe for a git branch identifier.
    """
    if value is None or value.startswith("-") or ".." in value:
        return False
    return bool(_GIT_SAFE_BRANCH_SUB_RE.fullmatch(value))


def _is_safe_ref_value(value: str | None) -> bool:
    """Tell whether `value` is a safe git ref identifier.

    Args:
        value: Decoded config entry value.

    Returns:
        `True` when `value` contains only safe ref characters.
    """
    return (
        value is not None
        and not value.startswith("-")
        and bool(_GIT_SAFE_REF_RE.fullmatch(value))
    )


def _is_safe_remote_url(value: str | None) -> bool:
    """Tell whether `value` is an allowlisted remote URL without `ext::`.

    Args:
        value: Decoded `remote.<name>.url` or `pushurl` value.

    Returns:
        `True` for `https://`, `http://`, `ssh://`, `git://`, or `git@` URLs.
    """
    return (
        value is not None
        and value.startswith(_GIT_SAFE_REMOTE_PREFIXES)
        and not any(c.isspace() or _is_control_char(c) for c in value)
    )


def _matches_resolved_hooks_path(
    raw: Path, repo_base: Path, expected_hooks: Path
) -> bool:
    """Verify `raw` canonically resolves to `expected_hooks` with no symlink tail.

    Args:
        raw: Absolute `core.hooksPath` candidate without `..`.
        repo_base: Resolved main repository checkout directory.
        expected_hooks: Expected real hooks directory.

    Returns:
        `True` when `raw` matches `expected_hooks` cleanly.
    """
    if raw == expected_hooks and expected_hooks.is_relative_to(repo_base):
        rel_depth = len(expected_hooks.relative_to(repo_base).parts)
        return has_no_symlink_tail(expected_hooks, rel_depth)
    try:
        resolved_expected = expected_hooks.resolve()
        rel_parts = resolved_expected.relative_to(repo_base.resolve()).parts
        return (
            raw.parts[-len(rel_parts) :] == rel_parts
            and has_no_symlink_tail(raw, len(rel_parts))
            and raw.resolve() == resolved_expected
        )
    except OSError, ValueError:
        return False


def _is_valid_hooks_path(
    value: str | None, repo_base: Path, expected_hooks: Path
) -> bool:
    """Verify `core.hooksPath` is an exact canonical absolute path to `expected_hooks`.

    Rejects relative paths, `~` tilde paths, `..` traversal, and symlinks inside
    the repository so `git` cannot diverge from the validated hooks directory.

    Args:
        value: Decoded `core.hooksPath` value.
        repo_base: Resolved main repository checkout directory.
        expected_hooks: Expected real hooks directory for this config file.

    Returns:
        `True` when `value` canonically names `expected_hooks`.
    """
    if not _is_plain_text_value(value) or expected_hooks.is_symlink():
        return False
    assert value is not None
    raw = Path(value)
    if value.startswith("~") or not raw.is_absolute() or ".." in raw.parts:
        return False
    return _matches_resolved_hooks_path(raw, repo_base, expected_hooks)


def _is_safe_worktree_config_entry(
    entry: GitConfigEntry, repo_base: Path, expected_hooks: Path
) -> bool:
    """Check one parsed `GitConfigEntry` against the tight `config.worktree` allowlist.

    Args:
        entry: Parsed config entry.
        repo_base: Resolved main repository checkout directory.
        expected_hooks: Expected hooks directory for this config file.

    Returns:
        `True` when the entry is allowlisted for `config.worktree`.
    """
    match (entry.section, entry.subsection, entry.key):
        case ("core", None, "hookspath"):
            return _is_valid_hooks_path(entry.value, repo_base, expected_hooks)
        case ("core", None, "sparsecheckout" | "sparsecheckoutcone"):
            return _is_git_bool_value(entry.value)
        case ("user", None, "name" | "email"):
            return _is_plain_text_value(entry.value)
        case _:
            return False


def _is_safe_main_core_entry(
    entry: GitConfigEntry, repo_base: Path, expected_hooks: Path
) -> bool:
    """Validate `[core]` entries permitted in main `.git/config`.

    Args:
        entry: Parsed `[core]` config entry without subsection.
        repo_base: Resolved main repository checkout directory.
        expected_hooks: Expected main `.git/hooks` directory.

    Returns:
        `True` when the `[core]` entry is allowlisted.
    """
    match entry.key:
        case "hookspath":
            return _is_valid_hooks_path(entry.value, repo_base, expected_hooks)
        case "repositoryformatversion":
            return entry.value in _GIT_REPO_FORMAT_VERSIONS
        case "autocrlf":
            return (
                entry.value is not None and entry.value.lower() in _GIT_AUTOCRLF_VALUES
            )
        case key if key in _GIT_MAIN_CORE_BOOL_KEYS:
            return _is_git_bool_value(entry.value)
        case _:
            return False


def _is_safe_branch_entry(entry: GitConfigEntry) -> bool:
    """Validate `[branch "<name>"]` entries permitted in main `.git/config`.

    Args:
        entry: Parsed `[branch ...]` config entry.

    Returns:
        `True` when branch subsection and value are allowlisted.
    """
    if not _is_safe_branch_sub(entry.subsection):
        return False
    match entry.key:
        case "remote" | "pushremote":
            return _is_safe_name(entry.value)
        case "merge":
            return _is_safe_ref_value(entry.value) and (entry.value or "").startswith(
                "refs/"
            )
        case "rebase":
            return (
                entry.value is None or entry.value.lower() in _GIT_BRANCH_REBASE_VALUES
            )
        case "gh-merge-base" | "vscode-merge-base":
            return _is_safe_ref_value(entry.value)
        case _:
            return False


def _is_safe_remote_entry(entry: GitConfigEntry) -> bool:
    """Validate `[remote "<name>"]` entries permitted in main `.git/config`.

    Args:
        entry: Parsed `[remote ...]` config entry.

    Returns:
        `True` when remote name and value are allowlisted.
    """
    if not _is_safe_name(entry.subsection):
        return False
    match entry.key:
        case "url" | "pushurl":
            return _is_safe_remote_url(entry.value)
        case "fetch":
            return entry.value is not None and bool(
                _GIT_SAFE_REFSPEC_RE.fullmatch(entry.value)
            )
        case "gh-resolved":
            return _is_safe_ref_value(entry.value)
        case _:
            return False


def _is_safe_main_config_entry(
    entry: GitConfigEntry, repo_base: Path, expected_hooks: Path
) -> bool:
    """Check one parsed `GitConfigEntry` against the main `.git/config` allowlist.

    Args:
        entry: Parsed config entry.
        repo_base: Resolved main repository checkout directory.
        expected_hooks: Expected main `.git/hooks` directory.

    Returns:
        `True` when the entry is allowlisted for main `.git/config`.
    """
    match (entry.section, entry.subsection, entry.key):
        case ("core", None, _):
            return _is_safe_main_core_entry(entry, repo_base, expected_hooks)
        case ("branch", _, _):
            return _is_safe_branch_entry(entry)
        case ("remote", _, _):
            return _is_safe_remote_entry(entry)
        case ("extensions", None, "worktreeconfig") | (
            "commit" | "tag",
            None,
            "gpgsign",
        ):
            return _is_git_bool_value(entry.value)
        case ("user", None, "name" | "email" | "signingkey"):
            return _is_plain_text_value(entry.value)
        case ("gpg", None, "format"):
            return (
                entry.value is not None
                and entry.value.lower() in _GIT_GPG_FORMAT_VALUES
            )
        case ("init", None, "defaultbranch"):
            return _is_safe_branch_sub(entry.value)
        case ("pull", None, "rebase"):
            return (
                entry.value is None or entry.value.lower() in _GIT_BRANCH_REBASE_VALUES
            )
        case _:
            return False


def entry_label(entry: GitConfigEntry) -> str:
    """Format a dotted config key label for `[git-guard]` diagnostics.

    Args:
        entry: Parsed config entry.

    Returns:
        Dotted `<section>[.<subsection>].<key>` identifier.
    """
    if entry.subsection is None:
        return f"{entry.section}.{entry.key}"
    return f"{entry.section}.{entry.subsection}.{entry.key}"


def partition_git_entries(
    entries: Sequence[GitConfigEntry],
    repo_base: Path,
    expected_hooks: Path,
    *,
    is_main_config: bool = False,
) -> tuple[list[GitConfigEntry], list[str]]:
    """Split parsed git config entries into allowlisted and rejected lists.

    Args:
        entries: Parsed `GitConfigEntry` items.
        repo_base: Resolved main repository checkout directory.
        expected_hooks: Expected hooks directory for `core.hooksPath`.
        is_main_config: Whether to validate against the main `.git/config`
            allowlist rather than the tighter `config.worktree` allowlist.

    Returns:
        `(kept_entries, rejected_labels)`.
    """
    checker = (
        _is_safe_main_config_entry if is_main_config else _is_safe_worktree_config_entry
    )
    kept: list[GitConfigEntry] = []
    rejected: list[str] = []
    for entry in entries:
        if checker(entry, repo_base, expected_hooks):
            kept.append(entry)
        else:
            rejected.append(entry_label(entry))
    return kept, rejected


def _format_git_value(value: str) -> str:
    """Format a safe config value canonically for writing back to disk.

    Args:
        value: Validated setting value.

    Returns:
        Unquoted string or double-quoted escaped string when needed.
    """
    needs_quotes = (
        not value
        or value[0] in " \t"
        or value[-1] in " \t"
        or any(c in value for c in '#;"\\')
    )
    if not needs_quotes:
        return value
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _format_section_header(section: str, subsection: str | None) -> str:
    """Format a `[section]` or `[section "subsection"]` header line.

    Args:
        section: Lowercased section name.
        subsection: Optional subsection string.

    Returns:
        Formatted INI section header line.
    """
    if subsection is None:
        return f"[{section}]"
    escaped = subsection.replace("\\", "\\\\").replace('"', '\\"')
    return f'[{section} "{escaped}"]'


def _format_entry_line(entry: GitConfigEntry) -> str:
    """Format a single `key` or `key = value` line for canonical rendering.

    Args:
        entry: Validated git config entry.

    Returns:
        Tab-indented INI variable line.
    """
    if entry.value is None:
        return f"\t{entry.raw_key}"
    return f"\t{entry.raw_key} = {_format_git_value(entry.value)}"


def render_git_config(entries: Sequence[GitConfigEntry]) -> str:
    """Render allowlisted `GitConfigEntry` items into canonical git config text.

    Args:
        entries: Validated config entries.

    Returns:
        Canonical INI text with tabs and escaped headers/values.
    """
    lines: list[str] = []
    current_header: tuple[str, str | None] | None = None
    for entry in entries:
        header = (entry.section, entry.subsection)
        if header != current_header:
            lines.append(_format_section_header(*header))
            current_header = header
        lines.append(_format_entry_line(entry))
    return "\n".join(lines) + "\n" if lines else ""
