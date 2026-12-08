<!-- wio
id = "wvh73d"
template = "feature.parent"
roots = ["@descendants"]
depends_on = ["j1nq1c"]
-->

# Action completion refs

## Purpose

A project needs `wio next` to wait for an action's result to land at the
project's chosen git ref before proposing dependent work.

## Goals

- Projects can choose which git ref must contain each action's completed run.
- Drivers can finish an action locally, see what is holding its handoff, and
  start the dependent action from a checkout that includes the landed result.

## Glossary

- **Completion ref** is the exact git ref named by an action's `completion_ref`
  setting, resolved against the local repository.
- **Locally complete** means an action's current pipeline completes under the
  Work's effective records and gate rules at `HEAD`.
- **Landed** means the current completed run is corroborated by the effective
  records at the action's completion ref and by the current checkout.

## Non-Goals

- Fetching, pushing, merging, creating worktrees, or querying a hosting service.
- Enforcing the workflow outside `wio next` advice.
- Reconstructing absent Work contracts or their pipelines from git history.

## Assumptions

- A-1. The driver fetches a remote-tracking ref before relying on its contents.
- A-2. The target's first-parent history carries the effective records through
  the project's existing merge or squash workflow.
- A-3. After a squash merge, the driver can start the dependent action on a
  checkout based on the ref that received the squash commit.

## Constraints

- The ref check preserves the `Wio-*` record format and derives its answer from
  local git reads, without writing repository, worktree, or event-log state.
- The integration acceptance tests exercise the handoff with local git
  histories and compare refs, the git index, worktree contents, and the event
  log before and after each `wio next` call.

## Visuals

The baseline at `94f0516` uses the current checkout records to advance from a
passed definition to delivery when its other prerequisites are satisfied.

```mermaid
flowchart LR
    Local["Define pipeline complete at HEAD"] --> Check{"Other prerequisites satisfied?"}
    Check -->|Yes| Deliver["Propose the first delivery stage"]
```

The proposed workflow adds a wait between local completion and the dependent
action when the action declares a completion ref.

```mermaid
flowchart LR
    Local["Define pipeline complete at HEAD"] --> Ref{"Matching completion at the configured ref?"}
    Ref -->|Evidence pending or unavailable| Wait["Explain where define must land"]
    Wait -->|Fetch and use the checkout with the landed result| Local
    Ref -->|Yes| Check{"Other prerequisites satisfied?"}
    Check -->|Yes| Deliver["Propose the first delivery stage"]
```

## Acceptance criteria

### **AC-1** The repository hands off from a landed definition

The repository's `define` action uses `refs/remotes/origin/main` as its
completion ref, and the defined Work can begin delivery after its current
definition lands there and is available in its delivery checkout.

#### Contract branch before and after a squash merge

- **Given** a locally approved definition in a feature worktree, the repository
  workflow configuration, and satisfied delivery dependencies.
- **When** `wio next <work>` runs there before the squash merge and again from
  a worktree based on `origin/main` after a fetch of the squash commit carrying
  the definition records.
- **Then** the first call identifies `define` and `refs/remotes/origin/main` as
  the pending handoff, and the second proposes the first delivery stage even
  though the feature-branch definition commit has a different object name.

#### A newer definition waits for its own landing

- **Given** an approved definition on `origin/main` and a later locally
  approved definition of the same Work on a feature branch.
- **When** `wio next <work>` runs in the feature worktree.
- **Then** it keeps delivery blocked and reports the pending definition
  handoff, even if the two runs contain the same trailer values.

### **AC-2** A locally complete action can hand off for publication

Landing policy and action guidance can coexist so a locally completed action
still tells the driver how to publish it while its successor waits.

#### Contract PR guidance while delivery waits

- **Given** `define` has an epilog to open or update the contract PR, its
  approved run supplies the latest effective, non-stale stage record for the
  active Work, and its completion ref lacks that run.
- **When** both forms of `wio next` run.
- **Then** both show the available epilog and the pending completion ref, and
  neither supplies a delivery stage command.
