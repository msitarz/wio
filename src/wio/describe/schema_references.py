# SPDX-License-Identifier: Apache-2.0
"""Reference-table boundaries for schema-bearing commands."""

from wio.describe.models import ReferenceTable


def schema_references(name: str) -> tuple[ReferenceTable, ...]:
    """Return the file-format reference tables associated with a command.

    The table contents are filled in during implementation.
    """
    titles = {
        "config": "Config authoring",
        "contracts": "Contract file format",
        "templates": "Template file format",
        "rules": "Rules file format",
        "trailers": "Trailer format",
    }
    title = titles.get(name)
    return (ReferenceTable(title=title, entries=()),) if title is not None else ()
