# SPDX-License-Identifier: Apache-2.0
"""System coverage for bootstrapping a project from `wio describe`."""

from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio

_CONFIG_EXTENSION = b"""\

[works]
hierarchy = "nesting"

[templates.kinds]
feature = "feature.leaf"

[stages.inspect]
goal = "Inspect the sample Work."
roots = ["@work"]
rules_include = ["demo.all"]

[stages.confirm]
gate = true
judge = "human"
"""

_TEMPLATE = b"""\
<!-- wio
kind = "feature"
shape = "leaf"
-->

# Feature

## Goals <!-- wio: required -->
"""

_CONTRACT = b"""\
+++
wio = 1
id = "aaa111"
template = "feature.leaf"
roots = []

[actions]
deliver = ["inspect", "review", "confirm"]
+++

# Sample Work

## Goals

- Inspect the sample project.
"""

_RULESET = b'[families]\nDOC = "Documentation"\n'

_RULE = b"""\
<!-- wio
code = "DOC001"
name = "describe-the-work"
-->

Describe the Work's outcome.
"""


def _extend_project(wio: Wio) -> None:
    """Create the config, template, contract, and rule shown by the references."""
    config = ".agents/wio/config.toml"
    wio.put(config, wio.read(config) + _CONFIG_EXTENSION)
    wio.put(".agents/wio/templates/feature.leaf.md", _TEMPLATE)
    wio.put(".agents/wio/works/sample/README.md", _CONTRACT)
    wio.put(".agents/wio/rules/demo/ruleset.toml", _RULESET)
    wio.put(".agents/wio/rules/demo/DOC001-describe-the-work.md", _RULE)


@pytest.mark.channels(Channel.CLI)
def test_describe_guides_project_authoring(wio: Wio) -> None:
    """The described layout, metadata, and forms produce a valid project."""
    # Given an empty git repository and guidance from the installed CLI
    assert wio.driver.git(["init", "--quiet"]).exit_code == 0
    overview = wio.run(["describe"])
    references = {
        "config": ("@work", "judge (human | omitted)"),
        "templates": ("heading directives",),
        "contracts": ("nesting",),
        "rules": ("<ruleset>.all",),
        "trailers": ("Wio-Stage",),
    }
    for command, examples in references.items():
        description = wio.run(["describe", command])
        assert description.exit_code == 0
        for example in examples:
            assert example in description.stdout

    # When the project is bootstrapped and extended using the authoring references
    initialized = wio.run(["init"])
    assert initialized.exit_code == 0, initialized.stderr
    _extend_project(wio)
    bootstrap_record = wio.run(["trailers", "none"])
    assert bootstrap_record.exit_code == 0, bootstrap_record.stderr
    wio.commit(f"chore: bootstrap the sample project\n\n{bootstrap_record.stdout}")
    trailers = wio.run(["trailers", "aaa111", "deliver", "inspect"])
    assert trailers.exit_code == 0, trailers.stderr

    # Then every validator accepts the project and the documented trailer form
    assert overview.exit_code == 0
    assert "wio init" in overview.stdout
    for command in ("config", "rules", "templates", "contracts"):
        checked = wio.run([command, "check"])
        assert checked.exit_code == 0, (checked.stdout, checked.stderr)
    for args in (["lock"], ["lock", "check"]):
        locked = wio.run(args)
        assert locked.exit_code == 0, (locked.stdout, locked.stderr)
    message = f"feat: inspect the sample Work\n\n{trailers.stdout}"
    checked_message = wio.run(["trailers", "check", "--require"], stdin=message)
    assert checked_message.exit_code == 0, (
        checked_message.stdout,
        checked_message.stderr,
    )
