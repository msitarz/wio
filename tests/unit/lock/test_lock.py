# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.lock` snapshot, TOML codec, `lock_id`, and diffing."""

import pytest

from wio.lock.api import lock_id

_SKIP = pytest.mark.skip(reason="architecture stub: pending implementation")


@_SKIP
def test_snapshot_and_serialize_are_deterministic() -> None:
    """AC-1: snapshotting and serializing twice yields byte-identical version-1 TOML."""
    # Given a repository with config, templates, rules, and a project skill
    # When build_snapshot and serialize run twice
    # Then both outputs are byte-identical version-1 TOML with sorted entries


@_SKIP
def test_parse_roundtrips_serialized_snapshot_and_rejects_malformed() -> None:
    """AC-1 & AC-2: parse round-trips valid TOML and raises WioError on malformed."""
    # Given a serialized LockSnapshot and a malformed TOML string
    # When parse runs on each
    # Then valid TOML round-trips identically and malformed TOML raises WioError


@_SKIP
def test_diff_snapshots_detects_added_removed_and_changed_entries() -> None:
    """AC-2: diff_snapshots reports added, removed, and changed workflow entries."""
    # Given an expected snapshot and an actual snapshot with drift
    # When diff_snapshots runs
    # Then each added, removed, and changed entry is reported deterministically


def test_lock_id_is_12_char_lower_hex_sha256_prefix() -> None:
    """AC-3: lock_id returns a deterministic 12-char lower-case hex SHA-256 prefix."""
    # Given serialized lockfile text and a 1-byte modified variant
    text = "version = 1\n"
    modified = "version = 2\n"

    # When lock_id runs on both
    first = lock_id(text)
    second = lock_id(text)
    other = lock_id(modified)

    # Then identical text gives the same 12-char hex id and modified text differs
    assert first == second
    assert len(first) == 12
    assert first == first.lower()
    assert all(ch in "0123456789abcdef" for ch in first)
    assert first != other
