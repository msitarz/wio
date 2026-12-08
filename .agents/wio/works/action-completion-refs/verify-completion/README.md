<!-- wio
id = "pmb4aa"
template = "feature.leaf"
roots = ["wio"]
depends_on = []
-->

# Verify action completion on a git ref

## Purpose

Projects need git evidence that the checked-out result of an action is the
current run recorded at that action's destination.

## Goals

- Project authors can declare a completion ref independently for each action.
- Workflow evaluation can distinguish a landed current run from an incomplete
  run, an older or different run on the ref, and a ref it cannot read.

## Assumptions

None.

## Visuals

At `94f0516`, `wio next` reads first-parent records at `HEAD` and evaluates
pipelines from those records. The proposed evaluation also reads the configured
ref and compares the effective evidence selected by each evaluation.

```mermaid
flowchart LR
    subgraph current["Baseline at 94f0516"]
        H["HEAD history"] --> S["Local pipeline state"]
    end
    subgraph proposed["Proposed completion evidence"]
        PH["HEAD history"] --> PS["Current run at HEAD"]
        PR["Configured ref history"] --> RS["Current run at the ref"]
        PS --> C["Compare the effective stage records"]
        RS --> C
    end
```

## Acceptance criteria

### **AC-1** An action can declare its completion ref

`[actions.<name>].completion_ref` accepts an optional TOML string naming one
fully qualified git ref under `refs/`. The syntax accepts exact ref names and
rejects shorthand, wildcard patterns, object IDs, and revision expressions.

#### Two independent destinations

- **Given** `define` configures `refs/remotes/origin/main` and `publish`
  configures `refs/heads/releases`.
- **When** `wio config check` and `wio config show --json` run.
- **Then** the syntax check accepts both declarations and the output shows
  each action's exact string independently, even before either ref exists.

#### Invalid input types and revision syntax

- **Given** `completion_ref` is set to an array or to a string such as `HEAD`,
  `refs/heads/main~1`, or `refs/heads/*`.
- **When** `wio config check` runs.
- **Then** it rejects the input and identifies the action's `completion_ref`.

#### The completion ref is omitted

- **Given** a project with an otherwise identical action that omits
  `completion_ref`.
- **When** the action is evaluated.
- **Then** its completion is determined by the existing local pipeline rules,
  with no additional ref resolution or history reads.

### **AC-2** Landing requires the current effective completion on both histories

A run qualifies as landed when the current pipeline is complete at both
`HEAD` and the configured ref and the effective records used to establish
completion match by git commit and position within that commit.
Evaluation on each revision uses the configured trailer reader, current
pipeline, gate mode, revert handling, and invalidation rules over first-parent
history. Ref names resolve to commits locally and the evaluation uses one
snapshot of each revision per invocation.

The evaluation for an action with a configured ref returns the first matching
outcome below.

| Outcome | Meaning |
| --- | --- |
| `local_incomplete` | The current run is incomplete or an on-demand action has no current run. |
| `no_stage_records` | The local pipeline passes using only bypassed gates and consumes zero stage records. |
| `ref_unavailable` | The locally complete run has records and the ref cannot be read. |
| `awaiting_ref` | The locally complete run has records and the readable ref lacks matching completion. |
| `landed` | Both histories establish completion from the same nonempty record evidence. |

An on-demand action's current run follows the existing rule that selects its
latest cycle from its fresh records. For `local_incomplete` and
`no_stage_records`, the outcome can be established from `HEAD` alone.

#### A local stage remains incomplete

- **Given** `HEAD` has the first stage of a new run, its required final gate
  is pending, and the configured ref has an older completed run.
- **When** the Work's action is evaluated.
- **Then** the outcome is `local_incomplete` and the local gate remains due.

#### Automatic mode can complete a pipeline with zero records

- **Given** a regular action has only an unconfirmed human gate, `WIO_AUTO`
  bypasses it, and both revisions have zero stage records for the action.
- **When** the Work's action is evaluated.
- **Then** the pipeline is locally complete and the outcome is
  `no_stage_records`, even if `HEAD` and the configured ref are the same commit.

#### Record evidence takes precedence over ref availability

- **Given** `WIO_AUTO` completes a local pipeline with zero records and its
  configured remote-tracking ref is absent from the clone.
- **When** the Work's action is evaluated.
- **Then** the outcome is `no_stage_records`.

#### Completion from a squash-merged checkout

- **Given** the ref contains a squash commit with the Work's folded approval
  records and `HEAD` is based on that commit.
- **When** the Work's action is evaluated.
- **Then** it is landed even when the original approval commits are absent
  from both histories and unrelated commits have since advanced the ref.

#### The source branch still has the pre-squash commits

- **Given** the ref contains a completed run in a squash commit and `HEAD`
  still uses the source branch's original stage commits.
- **When** the active Work's action is evaluated in the source checkout.
- **Then** completion on the ref cannot corroborate the run in that checkout,
  so the evidence remains pending there.

#### Identical records from different runs

- **Given** the ref contains an older completed run and `HEAD` contains a
  later completed run with the same trailer values in different commits.
- **When** the Work's action is evaluated.
- **Then** the current run is locally complete and remains pending on the ref.

#### Each action is checked at its own ref

- **Given** the same branch contains the completed records for `define` and
  `publish`, and only `define`'s configured ref contains those records.
- **When** both actions are evaluated from that branch.
- **Then** `define` is landed and `publish` remains pending on its own ref.

#### A revert invalidates the ref's completion

- **Given** the same completion was present at `HEAD` and at the ref, and the
  ref now has a standard git revert of the required final record's commit.
- **When** the Work's action is evaluated from the unchanged checkout.
- **Then** the ref no longer establishes completion and the action is pending.

#### An invalidation on the ref supersedes the shared run

- **Given** the two histories share a completed delivery, and the ref has a
  newer amendment that the delivery action lists in `invalidated_by`.
- **When** delivery is evaluated from the unchanged checkout.
- **Then** the action is pending because the shared run is stale on the ref.

#### Automatic mode still needs recorded landing evidence

- **Given** `WIO_AUTO` bypasses an unconfirmed final human gate, and the other
  required records for the locally complete run exist only at `HEAD`.
- **When** the Work's action is evaluated.
- **Then** it is locally complete and remains pending on the completion ref.

### **AC-3** Unreadable refs yield a distinct outcome

The completion check distinguishes an unresolved or unreadable local ref from
a readable ref whose effective history lacks matching evidence.

#### Tracking ref has not been fetched

- **Given** an action is locally complete with effective stage records and
  names a well-formed remote-tracking ref that is absent from the clone.
- **When** the Work's action is evaluated.
- **Then** the result identifies the exact ref as unavailable and leaves the
  local pipeline result complete.
