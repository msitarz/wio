# SPDX-License-Identifier: Apache-2.0
"""The ports of `wio.io`: how wio reaches the world outside the process.

These ports are shared infrastructure that `wio.io` owns, an exception to the
rule that the consumer owns its ports. A component reaches the filesystem,
standard streams and the repository through them. The architecture README
describes the installed metadata exception for the `wio describe` overview.
No port names a tool. Separating `History` from `Repository` lets a component
that reads revisions depend on the revision methods alone.
Provisional: the members of `FileSystem` and `History`, and `show_index` and
`is_dirty` of `Repository`, which the trailers Work may still extend, are
the ones the data flows of the scope document need, and the Work that needs a
new member adds it, such as a `FileSystem` member for walking a tree; `root` and
`identity` of `Repository` and `Stdio` are required as written.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol, TextIO

from wio.models.commits import Commit

class FileSystem(Protocol):
    """Reads and writes files and lists directories.

    Paths are absolute or relative to the working directory, and a failure to
    reach a file raises the `OSError` subclass that describes it.
    """

    def resolve(self, path: Path) -> Path:
        """Resolve a path to an absolute path, following symbolic links.

        The path need not exist. Relative paths start at the working directory.

        Args:
            path: The path to resolve.

        Returns:
            The resolved absolute path.

        Raises:
            OSError: If the path cannot be resolved.
        """
        ...

    def read_text(self, path: Path) -> str:
        """Read a file as UTF-8 text.

        Args:
            path: The file to read.

        Returns:
            The file's content, with its line ends as stored.

        Raises:
            FileNotFoundError: If the file does not exist.
            UnicodeDecodeError: If the file is not valid UTF-8.
        """
        ...

    def read_bytes(self, path: Path) -> bytes:
        """Read a file as it is stored, for hashing.

        Args:
            path: The file to read.

        Returns:
            The file's bytes.

        Raises:
            FileNotFoundError: If the file does not exist.
        """
        ...

    def write_text(self, path: Path, text: str) -> None:
        """Write a file as UTF-8 text, creating its parent directories.

        Args:
            path: The file to write.
            text: The content, written exactly as given.
        """
        ...

    def append_text(self, path: Path, text: str) -> None:
        """Append UTF-8 text to a file in one write, creating it if needed.

        The text reaches the file in a single append, so writers that run at
        the same time do not interleave their lines.

        Args:
            path: The file to append to, whose parents are created.
            text: The content, appended exactly as given.
        """
        ...

    def exists(self, path: Path) -> bool:
        """Tell whether a path exists.

        Args:
            path: A file or directory.

        Returns:
            True when the path exists.
        """
        ...

    def is_dir(self, path: Path) -> bool:
        """Tell whether a path is a directory.

        Args:
            path: Any path.

        Returns:
            True when the path exists and is a directory.
        """
        ...

    def is_file(self, path: Path) -> bool:
        """Tell whether a path is a regular file.

        Args:
            path: Any path.

        Returns:
            True when the path exists and is a regular file.
        """
        ...

    def is_symlink(self, path: Path) -> bool:
        """Tell whether a path is a symbolic link, whatever it points to.

        Args:
            path: Any path.

        Returns:
            True when the path is a symbolic link, also one that is broken.
        """
        ...

    def list_dir(self, path: Path) -> Sequence[Path]:
        """List a directory's entries.

        Args:
            path: The directory.

        Returns:
            The entries sorted by name, so output never depends on the
            filesystem's order.

        Raises:
            FileNotFoundError: If the path does not exist.
            NotADirectoryError: If the path is not a directory.
        """
        ...

    def symlink(self, path: Path, target: Path) -> None:
        """Create a symbolic link at `path` pointing to `target` verbatim.

        Guarantees:
            - Creates parent directories of `path` as needed.
            - Stores `target` verbatim as the symbolic link target without
              resolving or rewriting relative targets.
            - Read-only `FileSystem` views refuse with `PermissionError`,
              matching `write_text`.

        Args:
            path: The symbolic link path to create.
            target: The link target path to store verbatim.

        Raises:
            FileExistsError: If `path` already exists.
            PermissionError: On read-only views or unwritable directories.
            OSError: If parent creation or link creation fails.
        """
        ...

class Stdio(Protocol):
    """The three standard streams of one run of wio.

    A command reads and writes only through these, never through `sys`, so a
    test can give it in-memory streams.
    """

    stdin: TextIO
    """The stream a command reads input from."""

    stdout: TextIO
    """The stream a command writes its results to."""

    stderr: TextIO
    """The stream a command writes notes, warnings and errors to."""

class Repository(Protocol):
    """Tells where the repository is and what state its index and changes are in.

    Every method raises `RuntimeError` when the working directory is not inside
    a repository, does not exist, is not a directory or cannot be entered, and
    when the tool that reads the repository cannot be run. The message says
    which, names the working directory (except when the tool cannot be run) and
    says what to do, so a caller can tell a person where it looked and what to
    try.
    """

    def root(self) -> Path:
        """Find the top of the working tree.

        Returns:
            The absolute path of the repository root, the base of every path
            that `History.show` and `History.list_files` take.
        """
        ...

    def identity(self) -> Path:
        """Find the path that identifies the clone.

        Returns:
            The absolute path that every checkout of one clone shares, so
            worktrees of one clone have the same identity.
        """
        ...

    def show_index(self, path: Path) -> str | None:
        """Read a file as it is staged in the index.

        Args:
            path: The file, relative to the repository root.

        Returns:
            The staged content, or `None` when the index has no such file.
        """
        ...

    def is_dirty(self) -> bool:
        """Tell whether the working tree has uncommitted changes.

        Returns:
            True when a tracked file differs from `HEAD` or the index, or when
            an untracked file that is not ignored exists.

        Raises:
            ValueError: If git status fails.
        """
        ...

class History(Protocol):
    """Reads the revisions of a repository, and never changes them.

    Every method raises `RuntimeError` when the working directory is not inside
    a repository, and `ValueError` for a revision or range that is rejected.
    """

    def rev_parse(self, revision: str) -> str:
        """Resolve a revision to a full commit id.

        Args:
            revision: A revision such as `HEAD`.

        Returns:
            The full commit id.
        """
        ...

    def history(self, revision_range: str) -> Sequence[Commit]:
        """List the commits of a revision range.

        Args:
            revision_range: A range such as `main..HEAD`.

        Returns:
            The commits oldest first, parents before children.
        """
        ...

    def first_parents(self, revision: str) -> Sequence[Commit]:
        """List a revision's ancestors along first parents.

        For `HEAD` in a repository with no commit (an unborn branch), returns
        an empty sequence.

        Args:
            revision: The revision to start from, such as `HEAD`.

        Returns:
            The commits newest first, starting with the revision's own, or an
            empty sequence for an unborn `HEAD`.
        """
        ...

    def list_files(self, revision: str) -> Sequence[Path]:
        """List the files of a revision's tree.

        Args:
            revision: The revision, such as `HEAD`.

        Returns:
            The paths relative to the repository root, sorted.
        """
        ...

    def show(self, revision: str, path: Path) -> str | None:
        """Read a file as it was at a revision.

        Args:
            revision: The revision, such as `HEAD`.
            path: The file, relative to the repository root.

        Returns:
            The file's content, or `None` when it did not exist then.
        """
        ...
