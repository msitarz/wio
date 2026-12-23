# `wio.templates`

The component behind `wio templates`: it finds the templates of a project, so
that every command that reads a template finds and builds them the same way.
Its terms are in the [glossary](../../../GLOSSARY.md), and
[Kinds and entry templates](../../../docs/concepts.md#kinds-and-entry-templates)
says what a template, a kind and an entry template are.

## Where it sits

The command reads the config through the `Settings` port, and the templates
through the `FileSystem` port, so it never knows the file or the loader. It
imports `wio.formats` for the metadata block and no other component, and
`wio.cli` wires the adapters.

```mermaid
flowchart LR
    cli["wio.cli"] --> command["TemplatesCommand"]
    command --> discover["discover"]
    command --> render["render_list"]
    discover --> block["wio.formats: read_metadata_block"]
    command -- "ports" --> io["wio.io: FileSystem, Repository"]
    command -- "ports" --> settings["wio.ports: Settings"]
```

## The shape of it

- **Discovery reports and does not raise.** [`discover`](discovery.py) returns
  the templates it could build and the problems it found as diagnostics, so
  `wio templates list` can refuse around them and a command that judges the
  templates can report every problem at once from the same walk.
- **`list` refuses before it filters.** A project with a template error is
  refused whatever `--kind` names, so a kind that is not declared never hides a
  broken template.
- **The walk is the Works directory's.** Finding templates follows the rules of
  [Which files are Works](../../../docs/concepts.md#which-files-are-works), so a
  file is a template by the same test as a Work is a contract. It is the walk in
  [`walk.py`](../io/walk.py) of `wio.io`, which any component may import and
  `wio.contracts` takes when it reads Works, so that the two cannot disagree
  about which files are there; discovery keeps only what is its own: building a
  template from a file and grouping the templates by name.
- **A template is named by its file,** which is why a template has no `name`
  key and a name cannot differ from where the template lives.
- **The check is one function for each concern.** [`check_templates`](check.py)
  walks with `discover`, reads each built template a second time, and runs the
  keys, the headings, the `[actions]` names and the kinds on them, so a problem
  in one template never hides another. It orders what it finds with
  [`order_diagnostics`](../models/diagnostics.py), by file, line and column with
  numbers as numbers, which `sort_diagnostics` does not do, and the command
  prints it in that order with [`render_check`](../formats/diagnostics.py).
- **Unknown-key punctuation and describe footer.** Unknown metadata key
  diagnostics end their opening clause with a period (before any
  `Did you mean` suggestion), and standalone `wio templates check` passes
  [`unknown_key_footer`](../models/diagnostics.py) to
  [`render_check`](../formats/diagnostics.py) so text mode appends its
  `wio describe templates` hint only when an unknown-key diagnostic is present
  (omitted for `--json`, clean output, and consolidated `wio check`).
- **The catalog answers for `wio.contracts`.** [`TemplatesCatalog`](catalog.py)
  finds a template by name from one discovery and says whether the check rejects
  it from one check, which is how `wio.contracts` reaches the templates without
  importing this package: it declares the port and `wio.cli` wires the two. A
  template that discovery could not build is rejected without being found.
- **A template that discovery could not build is judged no further.** Its own
  error is what the check reports for it, so an unknown key or a wrong directive
  in the same file shows once the error is fixed.
- **A template that discovery could not build is not reported missing.** A
  refused directory is the one error, and an entry template whose file has an
  error of its own is not an entry template that is missing.
