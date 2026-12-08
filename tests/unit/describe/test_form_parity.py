# SPDX-License-Identifier: Apache-2.0
"""Unit tests for CLI form parity in `wio.describe` (AC-1 and AC-2)."""

from wio.describe import describe_command


def test_ac1_contracts_log_and_trailers_forms_are_registered() -> None:
    """AC-1 stub: descriptors exist for `contracts`, `log`, and `trailers`."""
    # Given the target command names for AC-1
    names = ("contracts", "log", "trailers")

    # When each command is described
    descriptions = [describe_command(name) for name in names]

    # Then each returns non-empty CommandForms
    assert all(desc.forms for desc in descriptions)


def test_ac2_rules_context_init_lock_and_trailers_forms_are_registered() -> None:
    """AC-2 stub: descriptors exist for `rules`, `context`, `init`, `lock`, `trailers`.

    Checks that each AC-2 command returns forms and invariants.
    """
    # Given the target command names for AC-2
    names = ("rules", "context", "init", "lock", "trailers")

    # When each command is described
    descriptions = [describe_command(name) for name in names]

    # Then each returns non-empty CommandForms and invariants
    assert all(desc.forms and desc.invariants for desc in descriptions)
