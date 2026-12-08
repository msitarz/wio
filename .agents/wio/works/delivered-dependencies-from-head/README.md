<!-- wio
id = "2z2m1n"
template = "feature.leaf"
roots = ["wio"]
depends_on = []
-->

# Recognize delivered dependencies after contract retirement

## Purpose

Allow active Works to keep their `depends_on` entries after a prerequisite
Work's contract is retired, without losing validation of missing or undelivered
dependencies.

## Goals

- Active Works referencing a retired Work ID in `depends_on` pass
  `wio contracts check` when effective git history establishes that the retired
  Work completed every dependency action the dependent requires.
- Projects control landing verification per action through the existing
  `[actions.<name>].completion_ref` setting and existing `Wio-*` trailers,
  without hardcoded action names or extra retirement markers.
- Active dependencies, missing IDs without qualifying delivery evidence,
  reverted deliveries, and unlanded deliveries continue to fail
  `wio contracts check` with actionable diagnostics.

## Non-Goals

- Changing `wio next` dependency blocking or completion-ref evaluation for
  retired Works.
- Reading historical contracts, templates, or `.agents/wio/config.toml` from
  earlier git revisions to reconstruct pre-migration workflows.
- Adding new configuration keys, retirement trailers, or hardcoded action names.

## Assumptions

- **A-1**: Treating workflow migrations (such as renaming a dependency action or
  adding mandatory stages to a template pipeline after a dependency was retired)
  as a check error that guides the driver to remove the stale `depends_on` entry
  is acceptable.

## Mechanisms

- `wio.contracts.checking` (`check_works`, `run_check`): validates missing
  `depends_on` IDs against the dependent Work's required dependency actions
  (derived from `@dependencies:<action>` in its resolved actions' `after` lists)
  and candidate pipelines gathered from current valid templates and
  `[works.defaults.actions]`, while preserving all active-dependency and cycle
  checks (behavior required; internal helper structure provisional).
- `wio.contracts.ports` and `wio.cli.table`: a consumer-owned port in
  `wio.contracts.ports`, wired in `wio.cli.table` to `wio.next.history`,
  `wio.next.state`, and `wio.next.completion`, supplies effective-record
  reading, pipeline completion evaluation, and `completion_ref` landing checks
  without cross-component imports (port shape provisional; component isolation
  required).
- `wio.contracts.ports.TemplateCatalog`: exposes the project's valid templates
  so `wio.contracts.checking` can collect candidate pipelines for each required
  dependency action alongside `[works.defaults.actions]` (method shape
  provisional).
- `wio.next.history`, `wio.next.state`, and `wio.next.completion`: existing
  `read_effective_records`, `RevisionSnapshots`, `evaluate_action_evidence`, and
  `evaluate_action_completion` provide first-parent revert-aware record reading,
  human-gate bypass, invalidation cutoffs, and `completion_ref` evidence
  matching (parity with `wio next` required).

## Constraints

- **Component isolation**: `wio.contracts` must not import `wio.next` or any
  sibling component, preserving the dependency direction in
  [`tach.toml`](../../../../tach.toml); verified at the Work level by
  `tach check` in `make check`.
- **Read-only and single-snapshot**: `wio contracts check` must not write to the
  working tree, git repository, or event log, and must resolve `HEAD` and each
  distinct `completion_ref` at most once per invocation; verified at the Work
  level by unit and acceptance tests in `make check`.
- **No hardcoded action names**: required dependency actions must be derived
  solely from `@dependencies:<action>` entries parsed via
  `wio.formats.after_ref.parse_after_ref`; verified at the Work level by unit
  and acceptance tests with non-default action names in `make check`.

## Visuals

At `ce78339`, `build_hierarchy` in
[`src/wio/contracts/hierarchy.py`](../../../../src/wio/contracts/hierarchy.py)
reports an error for every `depends_on` ID absent from active Works. The
proposed check keeps active-graph and cycle validation unchanged and evaluates
absent IDs against current candidate pipelines, `HEAD` effective records, and
any configured `completion_ref`.

```mermaid
flowchart LR
    subgraph current["Baseline at ce78339"]
        C1["depends_on ID"] --> C2{"Active Work?"}
        C2 -- yes --> C3["Check graph and cycles"]
        C2 -- no --> C4["Error: not a Work"]
    end
    subgraph proposed["Proposed check"]
        P1["depends_on ID"] --> P2{"Active Work?"}
        P2 -- yes --> P3["Check graph and cycles"]
        P2 -- no --> P4["Derive @dependencies:<action> targets"]
        P4 --> P5["Evaluate candidate pipelines at HEAD"]
        P5 --> P6{"completion_ref set?"}
        P6 -- no --> P7["Pass or error with guidance"]
        P6 -- yes --> P8["Verify landed evidence on ref"]
        P8 --> P7
    end
```

## Acceptance criteria

### **AC-1** Retired dependencies with complete delivery evidence at `HEAD` pass

An active Work whose `depends_on` lists a retired Work ID passes
`wio contracts check` (exit code `0`, no error `Diagnostic` for that ID) when
effective `Wio-*` records reachable along first-parent history from `HEAD`
establish completion of every dependency action required by the dependent Work.

For each dependent Work, required dependency actions are the distinct `<action>`
names referenced by `@dependencies:<action>` entries in the `after` lists of
that Work's resolved actions (parsed with `parse_after_ref`). For each required
action, candidate pipelines are the distinct resolved stage tuples declared for
that action across the project's current valid templates and
`[works.defaults.actions]`. A retired dependency satisfies a required action at
`HEAD` when its effective records (read with `config.trailers.reader`, applying
standard git revert dropping and `invalidated_by` cutoffs) complete at least one
candidate pipeline for that action under `evaluate_action_evidence` semantics
with non-empty consumed record evidence (so zero-record completion of a
human-gate-only pipeline never satisfies a retired dependency). Active
dependencies and cycle detection remain unchanged.

#### Retired dependency delivered in commit history

- **Given** Work `A` completed its required `deliver` pipeline (including via a
  squash commit carrying folded `Wio-*` records) and its contract was removed,
  and active Work `B` lists `depends_on = ["A"]` with `deliver` waiting on
  `@dependencies:deliver`.
- **When** `wio contracts check` runs.
- **Then** `B`'s dependency on `A` produces no diagnostic and the check exits
  `0`.

#### Custom dependency action name without hardcoding

- **Given** a project whose config has no `deliver` action and instead declares
  action `ship` with `after = ["@dependencies:ship"]`, retired Work `A` has
  effective records completing a current `ship` pipeline at `HEAD`, and active
  Work `B` lists `depends_on = ["A"]`.
- **When** `wio contracts check` runs.
- **Then** `B`'s dependency on `A` passes without requiring any action named
  `deliver`.

#### Multiple required dependency actions

- **Given** active Work `B` has resolved actions whose `after` lists reference
  both `@dependencies:design` and `@dependencies:ship`, and retired Work `A` has
  completed `design` at `HEAD` but not `ship`.
- **When** `wio contracts check` runs.
- **Then** `wio contracts check` exits `1` and reports an error on `B` for `A`.

#### Dependent with no `@dependencies:<action>` configured

- **Given** none of active Work `B`'s resolved actions declare a
  `@dependencies:<action>` entry in `after`, and `B` lists a removed Work ID `A`
  in `depends_on`.
- **When** `wio contracts check` runs.
- **Then** `wio contracts check` exits `1` and reports
  ``The dependency `A` is not a Work`` at `B`'s path.

#### Active dependencies and cycle detection stay unchanged

- **Given** active Works `A` and `B` both have contracts in the working tree and
  form a dependency cycle (or `B` depends on active incomplete `A`).
- **When** `wio contracts check` runs.
- **Then** active-Work validation and cycle reporting behave identically to
  existing `wio contracts check` without treating active Works as retired.

### **AC-2** Bypassable human gates require no pass trailer for retired dependencies

Evaluating a retired dependency's completion bypasses unconfirmed or
agent-passed `judge = "human"` gates regardless of whether `WIO_AUTO` is set in
the environment, while continuing to enforce agent-judged gates and explicit
non-`pass` (`fail` or `unknown`) gate records.

#### Unconfirmed human gate bypassed without `WIO_AUTO`

- **Given** a candidate pipeline ends with a `judge = "human"` gate (`confirm`),
  retired Work `A` has effective records passing every preceding stage and gate
  at `HEAD` with no `confirm` trailer, and `WIO_AUTO` is unset.
- **When** `wio contracts check` runs on active Work `B` with
  `depends_on = ["A"]`.
- **Then** `B`'s dependency on `A` passes.

#### Explicit non-pass record on a human gate blocks satisfaction

- **Given** retired Work `A`'s latest effective record for a `judge = "human"`
  gate has `Wio-Result: fail` (or `unknown`) with no later retry and pass.
- **When** `wio contracts check` runs on active Work `B` with
  `depends_on = ["A"]`.
- **Then** `wio contracts check` exits `1` and reports an error on `B` for `A`.

#### Unpassed agent-judged gate is not bypassed

- **Given** a candidate pipeline includes a `judge = "agent"` gate that has no
  effective `pass` record for retired Work `A`.
- **When** `wio contracts check` runs on active Work `B` with
  `depends_on = ["A"]`.
- **Then** `wio contracts check` exits `1` and reports an error on `B` for `A`.

### **AC-3** Configured `completion_ref` enforces landing parity with `wio next`

When a required dependency action configures `[actions.<name>].completion_ref`,
a retired dependency satisfies that action only if at least one candidate
pipeline produces outcome `landed` under `evaluate_action_completion` semantics:
both `HEAD` and `completion_ref` complete that candidate pipeline with the same
non-empty `(commit, position)` effective record evidence, using a single cached
snapshot per revision per invocation. When `completion_ref` is omitted, `HEAD`
supplies all evidence and no other ref is resolved.

#### Delivery landed on `completion_ref`

- **Given** the required action configures
  `completion_ref = "refs/remotes/origin/main"`, `refs/remotes/origin/main`
  contains the squash commit with retired Work `A`'s completed delivery records,
  and `HEAD` is based on that commit.
- **When** `wio contracts check` runs on active Work `B` with
  `depends_on = ["A"]`.
- **Then** `B`'s dependency on `A` passes.

#### Delivery complete at `HEAD` but not yet landed on `completion_ref`

- **Given** retired Work `A`'s delivery is complete at `HEAD`, the required
  action configures `completion_ref = "refs/remotes/origin/main"`, and
  `refs/remotes/origin/main` does not contain that completion evidence (whether
  absent, older, or pre-squash mismatch).
- **When** `wio contracts check` runs on active Work `B` with
  `depends_on = ["A"]`.
- **Then** `wio contracts check` exits `1` and reports an error at `B`'s path
  naming `A`, the action, and `refs/remotes/origin/main`.

#### Configured `completion_ref` is absent or unreadable

- **Given** retired Work `A`'s delivery is complete at `HEAD` with non-empty
  stage records, and the required action's `completion_ref` does not exist in
  the local repository.
- **When** `wio contracts check` runs on active Work `B` with
  `depends_on = ["A"]`.
- **Then** `wio contracts check` exits `1` and reports an error at `B`'s path
  identifying `A` and the unavailable `completion_ref`.

#### Zero-record completion does not satisfy `completion_ref`

- **Given** a candidate pipeline contains only a bypassable `judge = "human"`
  gate, the required action configures `completion_ref`, and `HEAD` has zero
  stage records for `A`.
- **When** `wio contracts check` runs on active Work `B` with
  `depends_on = ["A"]`.
- **Then** `wio contracts check` exits `1` and reports an error on `B` for `A`.

#### Delivery reverted on `completion_ref`

- **Given** `HEAD` and `completion_ref` shared retired Work `A`'s completion
  records, and `completion_ref` now contains a standard git revert of the
  commit carrying the required final record.
- **When** `wio contracts check` runs on active Work `B` with
  `depends_on = ["A"]`.
- **Then** `wio contracts check` exits `1` and reports an error on `B` for `A`
  naming `completion_ref`.

### **AC-4** Unsatisfied missing dependencies fail with actionable diagnostics

Any absent `depends_on` ID that fails to satisfy the required dependency
action(s) emits a `Diagnostic(severity="error", where=<dependent posix path>,
message=...)` and causes `wio contracts check` (text and `--json`) to exit `1`,
preserving the existing missing-Work message when no non-reverted records exist
and guiding the driver to remove stale entries when non-reverted history records
exist but do not match any current candidate pipeline.

#### Unknown ID with no history records

- **Given** active Work `B` lists `depends_on = ["ghost1"]` and `HEAD` has no
  non-reverted `Wio-*` records for `ghost1` (including an unborn `HEAD` with no
  commits).
- **When** `wio contracts check` runs.
- **Then** `wio contracts check` exits `1` and reports
  ``The dependency `ghost1` is not a Work`` at `B`'s path.

#### Only qualifying delivery record was reverted

- **Given** retired Work `A`'s delivery commit at `HEAD` was reverted by a
  later `This reverts commit <sha>.` commit, leaving no qualifying delivery
  evidence.
- **When** `wio contracts check` runs on active Work `B` with
  `depends_on = ["A"]`.
- **Then** `wio contracts check` exits `1` and reports an error on `B` for `A`.

#### Partial delivery or invalidated run

- **Given** retired Work `A` has only an early stage recorded at `HEAD`, or its
  delivery was followed by an effective record matching `invalidated_by` (such
  as `amend`) with no subsequent completed delivery.
- **When** `wio contracts check` runs on active Work `B` with
  `depends_on = ["A"]`.
- **Then** `wio contracts check` exits `1` and reports an error on `B` for `A`.

#### History records do not match current workflow pipelines

- **Given** retired Work `A` has non-reverted `Wio-*` records at `HEAD` (for
  example under an older action name `delivering` or a superseded stage list)
  that do not complete any current candidate pipeline for the required action.
- **When** `wio contracts check` runs on active Work `B` with
  `depends_on = ["A"]`.
- **Then** `wio contracts check` exits `1` and reports an error at `B`'s path
  stating that `A`'s history records do not satisfy the required action under
  the current pipelines and suggesting removing `A` from `depends_on` if it was
  already delivered under an older workflow.

## Additional context

- [`docs/concepts.md`](../../../../docs/concepts.md) and
  [`docs/workflow.md`](../../../../docs/workflow.md) describe contract
  retirement, `depends_on`, and `completion_ref`.
- [`src/wio/next/README.md`](../../../../src/wio/next/README.md) documents the
  first-parent effective-record, revert, `WIO_AUTO`, and `completion_ref`
  guarantees that `wio contracts check` must match.
