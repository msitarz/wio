<!-- wio
id = "djmz9p"
template = "feature.leaf"
roots = ["wio"]
depends_on = ["pmb4aa"]
-->

# Guide dependent actions through publication

## Purpose

Drivers need to know why a locally completed action is holding up the next
step and which ref must receive its result.

## Goals

- `wio next` respects each configured prerequisite's landing outcome before
  recommending a dependent stage.
- Agents and JSON consumers can identify and resolve a publication blocker
  without losing a ready stage for an unrelated Work.

## Assumptions

None.

## Visuals

At `94f0516`, the aggregate command lists ready Works and a targeted command
can also show a blocked or done Work. With completion refs, an active Work
waiting for publication is visible through both forms as blocked, with the
ref and prerequisite identified alongside any existing blockers.

```mermaid
flowchart LR
    subgraph current["Baseline at 94f0516"]
        R["Ready Work"] --> A["Aggregate and targeted output"]
        B["Blocked or done Work"] --> T["Targeted output"]
    end
    subgraph proposed["Proposed addition"]
        P["Active Work awaiting landing"] --> N["Aggregate and targeted blocked output with ref"]
    end
```

## Acceptance criteria

### **AC-1** Publication prerequisites block dependent stage advice

For `after` targets with an applicable pipeline on an active Work, a configured
completion ref adds a landing prerequisite to the existing action order.
This applies to a plain action name and the `@dependencies:<action>` and
`@descendants:<action>` forms. Any outcome other than `landed` yields `blocked`
and withholds the `wio context` command for the dependent stage. A locally
complete active Work with outstanding landing prerequisites for its completed
actions reports `blocked` before it reports `done`. Other gate and dependency
conditions continue to apply.

An explicit `after` target with a completion ref may name an on-demand action.
An unstarted or incomplete target blocks the consumer as `local_incomplete`.
The engine continues to skip unstarted on-demand actions when proposing
stages. A started target's completed current run clears its prerequisite once
it lands. In the absence of a configured ref, existing on-demand selection and
prerequisite behavior applies.

#### Local stages can finish before the ref is available

- **Given** the first action has a ready stage and its completion ref is
  absent locally.
- **When** `wio next <work>` runs.
- **Then** it proposes that stage with its command so the action can finish
  locally.

#### Explicit action order waits for landing

- **Given** two actions are ordered by `after`, and the first is locally
  complete with a pending completion ref.
- **When** `wio next <work>` runs before the first run lands and again from a
  checkout whose evidence qualifies after landing.
- **Then** the first call reports the proposed successor as blocked without a
  stage command, and the second can propose it when its other prerequisites
  are satisfied.

#### Active scoped prerequisites name the blocking Work

- **Given** a consumer is waiting for `@dependencies:build` or
  `@descendants:build` on an active Work whose `build` is locally complete but
  pending at its completion ref.
- **When** the consumer's next step is requested.
- **Then** the consumer is blocked and identifies the producing Work, `build`,
  and that action's completion ref. When all such evidence lands, the existing
  dependency checks can advance the consumer.

#### An on-demand prerequisite is started by the driver

- **Given** a scoped `after` entry names an active Work's on-demand `audit`
  action with a readable completion ref, and `audit` has no current run.
- **When** the consumer is inspected before the driver starts `audit`, after
  the run completes with effective stage records only in the local checkout,
  and after the matching completion lands and is visible in the checkout.
- **Then** the outcomes are `local_incomplete`, `awaiting_ref`, and satisfied
  respectively, and the initial inspection proposes no `audit` stage.

#### Terminal action awaits publication

- **Given** a locally complete last action with a completion ref that has yet
  to corroborate it, and the Work contract remains active.
- **When** either form of `wio next` runs.
- **Then** it reports the Work as blocked on that action and ref, without a
  successor or stage command.

### **AC-2** Both CLI forms expose actionable ref blockers

Both forms of `wio next` include active Works blocked on publication, alongside
their existing output. Text identifies the producing Work id, action, ref, and
reason. An unavailable ref advises checking or fetching it, and pending
evidence advises landing the current run and using a checkout that includes
the landed result. For a locally incomplete action, the advice identifies the
action to finish. For `no_stage_records`, it explains that landing requires
recorded stage evidence.

Each JSON Work object carries `completion_blockers` when it has ref blockers.
The field is an array sorted by `work_id`, `action`, and `ref`, with one object
per blocker. The four string fields are `work_id`, `action`, `ref`, and
`reason`. The reason is the unsatisfied outcome from the completion check
(`local_incomplete`, `no_stage_records`, `awaiting_ref`, or `ref_unavailable`).
An object without ref blockers omits the field. Existing stage metadata and
`blocked_by` keep their types and meanings, including scoped Work ids for
scoped blockers.

#### One Work waits while an unrelated Work remains ready

- **Given** the first Work has a locally complete `define` with effective
  stage records, its readable `refs/remotes/origin/main` lacks matching
  completion, and a second, unrelated Work is ready.
- **When** `wio next` runs in text and JSON, and `wio next <work> --json`
  targets the waiting Work.
- **Then** the aggregate listing includes both Works. Both JSON forms show
  the waiting Work as `blocked` with `command` set to `null` and a single
  completion blocker naming the definition Work, `define`, its ref, and
  `awaiting_ref`. The ready Work retains its stage command.

#### A ref is missing only in the local clone

- **Given** an action is locally complete with effective stage records and
  needs a remote-tracking ref that is absent locally.
- **When** either form of `wio next` runs.
- **Then** the Work is blocked, the reason identifies the missing ref and
  explains how to make it available, and JSON uses `ref_unavailable`.

### **AC-3** Unconfigured workflows keep their existing behavior

When no completion ref applies, the workflow uses its existing stage,
readiness, and rendering behavior, including the configured prologs and
epilogs and aggregate entries made visible by epilogs.

#### An existing workflow has no completion refs

- **Given** a repository with a ready Work showing a prolog, a done Work
  showing an available epilog, and an unrelated blocked Work with no guidance,
  and no `completion_ref` settings.
- **When** both forms of `wio next` run in text and JSON.
- **Then** the output and exit behavior match the workflow with action
  guidance alone. The aggregate form lists the ready and epilog-bearing Works,
  and the unrelated blocked Work remains available through the targeted form.
