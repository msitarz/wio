# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `WIO_AUTO` and `WIO_*` invariants in `wio.describe` (AC-4)."""

from wio.describe.registry import describe_command


def test_describe_documents_wio_auto_and_wio_env_invariants() -> None:
    """AC-4: describe_command documents WIO_AUTO and WIO_* logging offline."""
    # Given the registered command descriptors

    # When next, context, and log are described
    next_desc = describe_command("next")
    context_desc = describe_command("context")
    log_desc = describe_command("log")

    # Then their invariants document WIO_AUTO bypass, guidance, and WIO_* logging
    next_text = " ".join(next_desc.invariants)
    assert "WIO_AUTO" in next_text
    assert 'judge = "human"' in next_text
    assert "agent-judged" in next_text
    assert "non-`pass`" in next_text

    context_text = " ".join(context_desc.invariants)
    assert "WIO_AUTO" in context_text
    assert 'judge = "human"' in context_text

    log_text = " ".join(log_desc.invariants)
    assert "WIO_*" in log_text
    assert "log.record_env_vars" in log_text
