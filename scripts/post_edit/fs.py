# SPDX-License-Identifier: Apache-2.0
"""Atomic, symlink-safe, and permission-resilient filesystem helpers."""

import os
import stat
from contextlib import suppress
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable


def is_real_dir(path: Path) -> bool:
    """Tell whether `path` is a real non-symlink directory.

    Args:
        path: Directory path to test.

    Returns:
        `True` when `path` is a directory and not a symlink.
    """
    return not path.is_symlink() and path.is_dir()


def is_real_file(path: Path) -> bool:
    """Tell whether `path` is a real non-symlink regular file.

    Args:
        path: File path to test.

    Returns:
        `True` when `path` is a regular file and not a symlink.
    """
    return not path.is_symlink() and path.is_file()


def has_no_symlink_tail(path: Path, depth: int) -> bool:
    """Check that `path` and its `depth - 1` nearest parents are not symlinks.

    Args:
        path: Target path to inspect.
        depth: Number of trailing path components to verify.

    Returns:
        `True` when none of the checked components is a symlink.
    """
    cur = path
    for _ in range(depth):
        if cur.is_symlink():
            return False
        cur = cur.parent
    return True


def make_owner_writable(path: Path, *, is_dir: bool) -> None:
    """Ensure owner read/write (and exec for directories) bits on non-symlinks.

    Args:
        path: Target file or directory path.
        is_dir: Whether `path` should receive directory traverse (`+x`) bit.
    """
    if path.is_symlink():
        return
    extra = stat.S_IRWXU if is_dir else stat.S_IRUSR | stat.S_IWUSR
    with suppress(OSError):
        path.chmod(path.stat().st_mode | extra)


def safe_unlink(path: Path) -> None:
    """Unlink `path`, restoring parent directory write bits on `PermissionError`.

    Args:
        path: File or symlink path to unlink.
    """
    try:
        path.unlink(missing_ok=True)
    except PermissionError:
        make_owner_writable(path.parent, is_dir=True)
        path.unlink(missing_ok=True)


def _rmtree_recover(
    func: Callable[[str], object], raw_path: str, exc: BaseException
) -> None:
    """Restore owner permissions and retry one failed `shutil.rmtree` step.

    Args:
        func: Filesystem removal callable invoked by `shutil.rmtree`.
        raw_path: Path string that failed removal.
        exc: Exception raised by `func`.
    """
    if not isinstance(exc, PermissionError):
        raise exc
    target = Path(raw_path)
    make_owner_writable(target.parent, is_dir=True)
    make_owner_writable(target, is_dir=target.is_dir())
    func(raw_path)


def remove_unexpected_path(path: Path) -> None:
    """Remove a symlink, regular file, or directory safely without following links.

    Args:
        path: Filesystem path to remove.
    """
    if path.is_symlink() or not path.is_dir():
        safe_unlink(path)
        return
    import shutil

    try:
        shutil.rmtree(path, onexc=_rmtree_recover)
    except PermissionError:
        make_owner_writable(path.parent, is_dir=True)
        shutil.rmtree(path, onexc=_rmtree_recover)


def _write_temp_and_replace(path: Path, content: str) -> None:
    """Create a sibling temp file with `content` and replace `path` atomically.

    Args:
        path: Destination file path.
        content: UTF-8 text to write.
    """
    import tempfile

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            handle.write(content)
        tmp_path.replace(path)
    except BaseException:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
        raise


def atomic_write_text(path: Path, content: str) -> None:
    """Write `content` atomically to `path` without following symlinks or hard links.

    Args:
        path: Destination file path.
        content: UTF-8 text to persist.
    """
    try:
        _write_temp_and_replace(path, content)
    except PermissionError:
        make_owner_writable(path.parent, is_dir=True)
        _write_temp_and_replace(path, content)


def safe_scandir(directory: Path) -> list[os.DirEntry[str]]:
    """Scan sorted `DirEntry` children of `directory`, recovering from `chmod 000`.

    Uses `os.scandir` so callers can inspect `is_symlink()` and `is_dir()`
    without extra `lstat` syscalls on platforms providing `d_type`.

    Args:
        directory: Non-symlink directory to enumerate.

    Returns:
        Sorted `os.DirEntry` items, or `[]` if unreadable after recovery.
    """
    try:
        with os.scandir(directory) as it:
            return sorted(it, key=lambda e: e.name)
    except PermissionError:
        make_owner_writable(directory, is_dir=True)
        try:
            with os.scandir(directory) as it:
                return sorted(it, key=lambda e: e.name)
        except OSError:
            return []
    except OSError:
        return []


def read_bytes_recovering_perms(path: Path) -> bytes:
    """Read bytes from `path`, restoring owner read bits on `PermissionError`.

    Args:
        path: Regular non-symlink file path.

    Returns:
        Raw file bytes.
    """
    try:
        return path.read_bytes()
    except PermissionError:
        make_owner_writable(path, is_dir=False)
        return path.read_bytes()


def clear_invalid_config(path: Path, *, keep_empty: bool) -> None:
    """Remove an invalid config path, optionally recreating an empty file.

    Args:
        path: Invalid config path to remove.
        keep_empty: Recreate an empty regular file when `True`.
    """
    remove_unexpected_path(path)
    if keep_empty:
        atomic_write_text(path, "")


def read_regular_utf8(
    path: Path, *, keep_file_on_error: bool = False
) -> tuple[str | None, str | None]:
    """Read a non-symlink regular file as UTF-8, remediating it if invalid.

    Args:
        path: Candidate file path.
        keep_file_on_error: When `True`, replace unreadable files with empty text
            instead of unlinking (used for main `.git/config`).

    Returns:
        `(text, None)` when readable, `(None, None)` when absent, or
        `(None, remediation_notice)` after remediating an invalid entry.
    """
    if path.is_symlink() or (path.exists() and not path.is_file()):
        clear_invalid_config(path, keep_empty=keep_file_on_error)
        return None, f"[git-guard] removed non-regular git config: {path}"
    if not path.exists():
        return None, None
    try:
        return read_bytes_recovering_perms(path).decode("utf-8"), None
    except OSError, UnicodeDecodeError:
        clear_invalid_config(path, keep_empty=keep_file_on_error)
        return None, f"[git-guard] removed unreadable git config: {path}"
