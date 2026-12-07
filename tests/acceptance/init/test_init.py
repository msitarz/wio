# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for `wio init` end-to-end project initialization."""

from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio


@pytest.mark.skip(reason="Pending implementation stage")
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_init_creates_config_and_advances_first_work(wio: Wio) -> None:
    """AC-1: `wio init` initializes a project that creates and advances a Work."""
    # Given an empty git repository without `.agents/wio/config.toml`
    # When `wio init` runs followed by config/contract checks, next, context, trailers
    # Then every command exits 0 and proposes `deliver / implement`
    raise NotImplementedError(str(wio))


@pytest.mark.skip(reason="Pending implementation stage")
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_init_refuses_existing_config_outside_repo_and_unsupported_flags(
    wio: Wio,
) -> None:
    """AC-2: `wio init` exits 2 on existing config, non-git dir, and invalid flags."""
    # Given existing config targets, a non-repository directory, or unsupported flags
    # When `wio init` runs
    # Then it exits 2 with empty stdout and leaves files untouched
    raise NotImplementedError(str(wio))
