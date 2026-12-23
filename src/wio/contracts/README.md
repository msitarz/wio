# `wio.contracts`

The component behind `wio contracts` (`new`, `list`, `show`, `check`,
`skeleton`). Concepts live in
[docs/concepts.md](../../../docs/concepts.md#what-it-is); local terms are in
[GLOSSARY.md](GLOSSARY.md).

## Package invariants

- **Read-only on existing contracts.** `wio contracts new` creates a Work, and
  no subcommand rewrites an existing contract file.
- **Single-parser boundary.** TOML and Markdown parsing stay in
  [`wio.formats`](../formats/README.md); this package consumes parsed blocks,
  headings, and directives through it.
- **Shared template validation.** Template problems are reported by
  `wio templates check`; `wio contracts check` points there instead of
  repeating template diagnostics.

## The group

[`command.py`](command.py) wires the five subcommands under `wio contracts`,
loading settings once and delegating to the subcommand modules.

## Listing the Works

[`listing.py`](listing.py) prints each Work's id, title, template, path, and
only its own roots, dependencies, and `[actions]` overrides (never inherited
values or status). Under `nesting`, children are indented under their parent;
under `flat`, it prints a plain sorted list. An unreadable tree or duplicate id
exits 2.

## Showing a Work

[`showing.py`](showing.py) accepts an id or a path (anything with `/` or ending
in `.md`) and prints the Work's facts, actions with pipeline sources, resolved
roots, dependents, and resolved contract. Non-Work paths fail with the exact
reason from
[Which files are Works](../../../docs/concepts.md#which-files-are-works).

## The resolved view of a Work

[`resolve.py`](resolve.py) merges inheritable ancestor sections into a contract
in ancestor-to-descendant order without mutating the source files.

## Looking up a Work for a record

[`lookup.py`](lookup.py) resolves a Work by id for `wio trailers` and
`wio context`, exposing its roots, action pipelines, and own item ids.

## Checking the Works

[`checking.py`](checking.py) validates metadata, bodies, active dependency
cycles (via [`hierarchy.py`](hierarchy.py)), and absent `depends_on` ids (via
[`retired.py`](retired.py), [`retired.pyi`](retired.pyi), and
[`ports.pyi`](ports.pyi)).

- **Unknown-key punctuation and describe footer.** Unknown metadata key
  warnings end their opening clause with a period (before any `Did you mean`
  suggestion), and standalone `wio contracts check` passes
  [`unknown_key_footer`](../models/diagnostics.py) to
  [`render_check`](../formats/diagnostics.py) so text mode appends its
  `wio describe contracts` hint only when an unknown-key diagnostic is present
  (omitted for `--json`, clean output, and consolidated `wio check`).
- **Retired dependency verification.** When a `depends_on` id is absent from
  active Works, the check derives required dependency actions solely from
  `@dependencies:<action>` entries in the dependent's resolved actions (no
  hardcoded action names) and verifies each target solely against the
  `Wio-Pipeline` recorded on the latest fresh effective record of that
  `(work_id, action)` through the consumer-owned
  [`RetiredDeliveryChecker`](ports.pyi) port (no candidate-template gathering or
  OR-matching). Dependents with no `@dependencies:<action>` report the absent id
  as unknown; missing `Wio-Pipeline`, malformed `Wio-Pipeline` (skipped during
  history parsing), or stages absent from `config.stages` fail verification
  rather than falling back to current templates.
- **Parity with `wio next` and single-snapshot reads.** `wio.cli` wires
  `RetiredDeliveryChecker` to [`wio.next`](../next/README.md) so `wio.contracts`
  stays isolated from sibling components. Verification is read-only, reads
  `HEAD` and each distinct `completion_ref` at most once per invocation (with no
  `History.list_files` or `History.show` calls), bypasses unconfirmed or
  agent-passed `judge = "human"` gates regardless of `WIO_AUTO`, requires
  non-empty consumed stage records, and honors reverts, `invalidated_by`
  cutoffs, and `completion_ref` landing checks.
- **Current-workflow scope.** Historical contracts, templates, and configs are
  never reconstructed from earlier commits; if non-reverted records do not
  satisfy the action under its recorded pipeline (for example, records from an
  older workflow), the diagnostic guides the driver to remove the stale
  `depends_on` entry ([`retired.pyi`](retired.pyi)). Outcome variants live in
  [`wio.models.retired`](../models/retired.py) and are covered by the
  [retired-dependency acceptance tests](../../../tests/acceptance/contracts/test_retired_dependencies.py).

```mermaid
flowchart LR
    D["depends_on ID"] --> A{"Active Work?"}
    A -- yes --> G["Check graph and cycles"]
    A -- no --> R["Derive @dependencies:<action> targets"]
    R --> H["Verify recorded Wio-Pipeline at HEAD"]
    H --> C{"completion_ref set?"}
    C -- no --> O["Pass or actionable error"]
    C -- yes --> L["Verify landed evidence on ref"]
    L --> O
```

## Modules

- Tree & discovery: [`discovery.py`](discovery.py),
  [`hierarchy.py`](hierarchy.py), [`lookup.py`](lookup.py),
  [`resolve.py`](resolve.py).
- Subcommands: [`command.py`](command.py), [`creation.py`](creation.py),
  [`listing.py`](listing.py), [`showing.py`](showing.py),
  [`skeleton.py`](skeleton.py), [`checking.py`](checking.py),
  [`retired.py`](retired.py), [`retired.pyi`](retired.pyi),
  [`body.py`](body.py).
- Ports & tests: [`ports.pyi`](ports.pyi),
  [unit tests](../../../tests/unit/contracts/).
