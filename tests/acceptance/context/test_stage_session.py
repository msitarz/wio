# SPDX-License-Identifier: Apache-2.0
"""Acceptance test stubs for `wio context` harness-resolved session (AC-5)."""

from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio
    from tests.sandbox import Sandbox

_ARGS = ["context", "k3m9xq", "deliver", "implementation"]
_CONFIG = ".agents/wio/config.toml"


@pytest.mark.skip(
    reason=(
        "Pending wiring/implementation of wio context stage session resolution "
        "(xk2n8n)."
    )
)
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_context_header_resolves_harness_session_and_omits_next_metadata(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-5 stub: `wio context` resolves `session` per harness and drops metadata."""
    # Given a context fixture whose implementation stage overrides session for codex
    wio.fixture("context/unreadable")
    override = (
        b"\n[stages.implementation]\n"
        b'goal = "Implement."\n'
        b'session = "any"\n'
        b'next_metadata = "model=luna"\n'
        b"[stages.implementation.harnesses.codex]\n"
        b'session = "fresh"\n'
    )
    wio.put(_CONFIG, wio.read(_CONFIG) + override)
    sandbox.env["WIO_HOME"] = str(sandbox.root.parent / "wio-home")

    # When `wio context` runs without and with CODEX_THREAD_ID
    default_out = wio.run([*_ARGS, "--inline"])
    sandbox.env["CODEX_THREAD_ID"] = "thread-1"
    codex_out = wio.run([*_ARGS, "--inline"])

    # Then session resolves to any by default, fresh in codex, and excludes metadata
    assert default_out.exit_code == 0
    assert "session: any" in default_out.stdout.splitlines()
    assert codex_out.exit_code == 0
    assert "session: fresh" in codex_out.stdout.splitlines()
    assert "model=luna" not in codex_out.stdout
    assert "next_metadata" not in codex_out.stdout
    assert "do not continue it" not in codex_out.stdout
