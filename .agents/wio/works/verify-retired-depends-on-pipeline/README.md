<!-- wio
id = "pagzxt"
template = "feature.leaf"
roots = ["wio"]
depends_on = []
-->

# Verify retired depends_on Works against their actual pipeline

## Purpose

Retired `depends_on` verification currently matches git history against any
current template pipeline, which rejects valid retired Works that used
per-contract `[actions]` overrides and falsely accepts prematurely retired Works
whose partial records happen to satisfy a lighter template.

## Goals

- Work records capture each action's exact resolved stage pipeline automatically
  in a `Wio-Pipeline` git trailer, verified at commit time and preserved by
  `wio trailers fold`.
- `wio contracts check` verifies every retired `depends_on` Work solely against
  its recorded `Wio-Pipeline` for each required `@dependencies:<action>` target,
  with zero extra git queries and no over-permissive template OR-matching.
- `wio describe` and repository documentation accurately describe the seven
  `Wio-*` record keys and recorded-pipeline retired-dependency verification.

## Non-Goals

- Reconstructing historical contracts, templates, or configs from git trees or
  deletion commits.
- Adding a backwards-compatibility fallback that OR-matches legacy commits
  lacking `Wio-Pipeline` against current templates.
- Changing `wio next` to verify absent or retired `depends_on` IDs; `wio next`
  remains active-only.
- Adding new CLI flags to `wio trailers` or `wio log review` for passing a
  pipeline manually.
- Rewriting existing commit history on `main`.

## Assumptions

None.

## Mechanisms

- `wio.formats.rendering` (`KEYS`, `render`) and `wio.formats.records` (`read`,
  `check_shape`) define, order, render, and syntax-check the `Wio-Pipeline`
  trailer key alongside the six existing `Wio-*` keys.
- `wio.trailers.write` (`run_write`, `TrailersReviewChecker.check`) attaches
  `Wio-Pipeline` automatically from `Contracts.pipeline(work, action)` when
  generating records and checking reviews.
- `wio.trailers.validation` (`validate_record`, `validate_names`) enforces exact
  `Wio-Pipeline` presence and equality against the staged contract at commit
  time while keeping post-hoc checks tolerant of omission.
- `wio.trailers.fold` (`FoldedRecord`, `fold_commits`, `render_block`) carries
  `Wio-Pipeline` through stage and multi-Work record folding.
- `wio.next.history` (`EffectiveRecord`, `_parse_record`) parses `Wio-Pipeline`
  from git commit messages into an optional tuple of stage names on each
  effective record.
- `wio.next.retired` (`RetiredDeliveryChecker`) resolves a retired Work's exact
  pipeline from the latest fresh effective record of `(work_id, action)` and
  verifies it through `evaluate_action_evidence` and
  `evaluate_action_completion`.
- `wio.contracts.checking`, `wio.contracts.retired`, and `wio.contracts.ports`
  delegate retired verification without gathering candidate template pipelines.
- `wio.describe` (`registry.py`, `examples.py`, `schema_references.py`),
  component `README.md` files, and `docs/concepts.md` document the seven trailer
  keys and recorded-pipeline retired-dependency verification.

## Constraints

- **Zero extra git subprocesses:** verified at the unit level in
  `tests/unit/next/test_retired.py` and `tests/unit/contracts/test_checking.py`
  using a recording `History` fake, `RetiredDeliveryChecker` and `check_works`
  invoke `History.first_parents("HEAD")` at most once and `History.rev_parse` +
  `History.first_parents` at most once per distinct `completion_ref` per
  invocation regardless of how many retired `depends_on` IDs are checked, with
  zero `History.list_files` or `History.show` calls.
- **Component isolation:** verified statically across `src/wio` and `tests` by
  `tach check`, `wio.contracts`, `wio.next`, and `wio.trailers` import no
  sibling components and connect only through `wio.cli` and their declared
  ports.
- **Read-only deterministic verification:** verified at the unit and acceptance
  levels (`tests/unit/contracts/`, `tests/unit/next/`,
  `tests/acceptance/contracts/test_retired_dependencies.py`),
  `wio contracts check` and `RetiredDeliveryChecker` perform no writes to the
  working tree, git repository, or event log and produce byte-identical text and
  JSON output for identical inputs.
- **Repository quality gates:** verified at the repository level by
  `make check` (`ruff`, `pyrefly`, `complexipy`, `tach`, `jscpd`,
  `check-literals`, `rumdl`, `typos`, `wio check`, and `pytest --cov` at or
  above 95% coverage) and `make slow` across `tests/acceptance/`.
- **Required vs. provisional design boundaries:** the `Wio-Pipeline` key name,
  its placement immediately after `Wio-Action` in `KEYS`, its comma-and-space
  stage-list grammar, `EffectiveRecord.pipeline`, `FoldedRecord.pipeline`,
  `RetiredDeliveryChecker.check_action(work_id, action, config)`, and removal of
  `candidate_pipelines` are required; private helper decomposition and whether
  unused `TemplateCatalog.valid_templates` is removed or retained are
  provisional.

## Visuals

Checked against baseline `17b5fa4` (`main`).

### Before (`17b5fa4`)

```mermaid
flowchart LR
    TC["TemplateCatalog.valid_templates()"] --> CP["wio.contracts.retired.candidate_pipelines()"]
    CFG["config.works.defaults.actions"] --> CP
    CP --> CHK["wio.contracts.checking._check_retired_dependency()"]
    CHK -- "check_action(id, action, pipelines, config)" --> RDC["wio.next.retired.RetiredDeliveryChecker"]
    GIT["History.first_parents(HEAD / ref)"] --> HIST["wio.next.history.EffectiveRecord (6 keys)"]
    HIST --> RDC
    RDC --> OR["OR-match any candidate pipeline"]
    TW["wio.trailers.write (6 keys)"] --> GIT
```

### After (proposed)

```mermaid
flowchart LR
    TW["~ wio.trailers.write (+ Wio-Pipeline)"] --> VAL["~ wio.trailers.validation (require exact Wio-Pipeline)"]
    TW --> FOLD["~ wio.trailers.fold (preserve Wio-Pipeline)"]
    TW --> GIT["History.first_parents(HEAD / ref)"]
    GIT --> HIST["~ wio.next.history.EffectiveRecord (+ pipeline)"]
    CHK["~ wio.contracts.checking._check_retired_dependency() (- candidate_pipelines)"] -- "~ check_action(id, action, config)" --> RDC["~ wio.next.retired.RetiredDeliveryChecker"]
    HIST --> RDC
    RDC --> EXACT["+ Verify exact pipeline from latest fresh record"]
```

## Acceptance criteria

### **AC-1** `Wio-Pipeline` record rendering and shape validation

`wio.formats` supports `Wio-Pipeline` as the seventh record key immediately
after `Wio-Action`, enforcing valid stage-list syntax while keeping it optional
in shape checks for historical compatibility.

Affected interfaces:

```python
KEYS: Final = (
    "Wio-Work",
    "Wio-Action",
    "Wio-Pipeline",
    "Wio-Stage",
    "Wio-Items",
    "Wio-Result",
    "Wio-Judge",
)


def render(fields: Mapping[str, str]) -> str: ...
def read(message: str, reader: Reader) -> Reading: ...
def check_shape(message: str, reader: Reader) -> list[Finding]: ...
```

- `wio.formats.rendering.render` emits `Wio-Pipeline` immediately after
  `Wio-Action` when present and rejects unknown keys with `ValueError`.
- `wio.formats.records.read` and `check_shape` recognize `Wio-Pipeline` as a
  known key (never `unknown-key`).

#### Valid `Wio-Pipeline` renders and passes shape check

- **Given** a record with `Wio-Work: abc123`, `Wio-Action: deliver`,
  `Wio-Pipeline: build, review, confirm`, and `Wio-Stage: build`.
- **When** rendered with `render` and checked with `check_shape` under both
  `"scan"` and `"git"` readers.
- **Then** `Wio-Pipeline` appears immediately after `Wio-Action` and
  `check_shape` returns no findings.

#### Absent `Wio-Pipeline` remains shape-valid on Work records

- **Given** a Work record containing only `Wio-Work`, `Wio-Action`, and
  `Wio-Stage` (no `Wio-Pipeline` line).
- **When** checked with `check_shape`.
- **Then** `check_shape` returns no findings.

#### Malformed or forbidden `Wio-Pipeline` is rejected as `malformed`

- **Given** a record whose `Wio-Pipeline` is empty, lacks a single space after a
  comma (e.g. `build,review` or `build,  review`), has a trailing/leading comma,
  contains a stage name outside `[a-z0-9][a-z0-9-]*`, repeats a stage name
  (e.g. `build, review, build`), or appears in a `Wio-Work: none` record.
- **When** checked with `check_shape`.
- **Then** `check_shape` returns a `Finding` with `kind == "malformed"` and
  `key == "Wio-Pipeline"`.

### **AC-2** Automatic `Wio-Pipeline` emission in `wio trailers`

`wio trailers <work> <action> <stage>` automatically emits the Work's resolved
pipeline in `Wio-Pipeline` without adding CLI flags, while `wio log review`
continues checking reviews unchanged.

Affected interfaces (`wio.trailers.write`):

```python
def run_write(services: Services, args: Namespace, stdio: Stdio) -> int: ...


class TrailersReviewChecker:
    def check(
        self,
        work: str,
        action: str,
        stage: str,
        result: str,
        judge: str,
        cites: Sequence[str],
    ) -> Accepted | Refusal: ...
```

#### Emits expanded resolved pipeline for presets, templates, defaults, and overrides

- **Given** an active Work whose action `deliver` resolves to
  `("build", "review", "confirm")` via a stage preset, template,
  `[works.defaults.actions]`, or per-contract `[actions]` override.
- **When** `wio trailers <work> deliver build` (or gate form with
  `--result pass`) runs.
- **Then** stdout contains `Wio-Pipeline: build, review, confirm` immediately
  after `Wio-Action: deliver` and exits 0.

#### Omits `Wio-Pipeline` when the Work lacks the action

- **Given** an active Work that does not declare action `amend` (while `amend`
  and `build` exist in config).
- **When** `wio trailers <work> amend build` runs.
- **Then** stderr emits the existing missing-action warning, stdout prints the
  record without `Wio-Pipeline`, and the command exits 0.

#### `wio log review` review checking remains intact

- **Given** an active Work with a gate stage and valid review arguments.
- **When** `TrailersReviewChecker.check` (invoked by `wio log review`) runs
  without a pipeline argument.
- **Then** it attaches the Work's resolved `Wio-Pipeline` internally during
  validation and returns `Accepted` without failing on missing `Wio-Pipeline`.

### **AC-3** Commit-time `Wio-Pipeline` enforcement and post-hoc name warnings

Commit-time record validation (`wio trailers check --require`) requires an exact
matching `Wio-Pipeline` whenever the Work has that action, while post-hoc checks
(`wio trailers check [PATH]` and `--ref-range`) allow omission and warn only on
undeclared stage names.

Affected interfaces (`wio.trailers.validation`, with `_OrderKey` ordering
`"Wio-Pipeline"` immediately after `"Wio-Action"`):

```python
def validate_record(
    fields: Sequence[Field], contracts: Contracts, config: Config
) -> list[Diagnostic]: ...


def validate_names(fields: Sequence[Field], config: Config) -> list[Diagnostic]: ...
```

#### Missing or mismatched `Wio-Pipeline` fails commit-time validation

- **Given** a commit message for active Work `abc123` whose resolved `deliver`
  pipeline is `("build", "review", "confirm")`.
- **When** `wio trailers check --require` checks a record that omits
  `Wio-Pipeline`, lists a different stage set (e.g. `build, confirm`), or lists
  the same stages in a different order (e.g. `review, build, confirm`).
- **Then** it exits 1 and emits an `error` diagnostic pointing to the
  `Wio-Pipeline` line (or the record's first line when absent).

#### Undeclared stage name in `Wio-Pipeline` fails commit-time validation

- **Given** a commit message whose `Wio-Pipeline` names a stage absent from
  `config.stages`.
- **When** `wio trailers check --require` runs.
- **Then** it exits 1 and emits an `error` diagnostic identifying the undeclared
  stage.

#### Retirement commit validates via `HEAD` fallback

- **Given** a commit that deletes `abc123`'s contract from the index while
  carrying `Wio-Work: abc123` and `Wio-Pipeline` matching `abc123`'s pipeline in
  `HEAD`.
- **When** `wio trailers check --require` runs against `staged_contracts`.
- **Then** it exits 0 with no `Wio-Pipeline` error.

#### Post-hoc check tolerates omitted `Wio-Pipeline` and warns on unknown stages

- **Given** a PR body or commit range checked with `wio trailers check` (without
  `--require`).
- **When** one record omits `Wio-Pipeline` and another names a stage absent from
  current `config.stages` in `Wio-Pipeline`.
- **Then** the omitted record produces no diagnostic, the unknown stage produces
  a `warning` diagnostic, and the command exits 0.

### **AC-4** `Wio-Pipeline` preservation and grouping in `wio trailers fold`

Folding commit ranges preserves `Wio-Pipeline` on folded records and merges
adjacent Works only when their recorded pipelines match.

Affected interfaces (`wio.trailers.fold`):

```python
@dataclass(frozen=True)
class FoldedRecord:
    works: tuple[str, ...]
    action: str
    stage: str
    items: tuple[str, ...]
    result: str | None
    judge: str | None
    pipeline: tuple[str, ...] | None = None


def fold_commits(commits: Sequence[Commit], reader: Reader) -> Folded: ...
def render_block(folded: Folded) -> str: ...
```

#### Consecutive same-stage records preserve the latest `Wio-Pipeline`

- **Given** two consecutive records for `(abc123, deliver, build)` where the
  first carries `Wio-Pipeline: build, review` and the second carries
  `Wio-Pipeline: build, review, confirm` (or omits `Wio-Pipeline`).
- **When** `fold_commits` and `render_block` run.
- **Then** the merged record keeps `later.pipeline` when present, otherwise
  `earlier.pipeline`, and renders `Wio-Pipeline` immediately after `Wio-Action`.

#### Multi-Work merge requires matching `Wio-Pipeline`

- **Given** adjacent records for `aaa111` and `bbb222` with identical action,
  stage, items, result, and judge.
- **When** both carry identical `Wio-Pipeline`, they fold into one multi-Work
  record carrying that `Wio-Pipeline`; when their `Wio-Pipeline` values differ
  (or one is `None` and the other is set), they remain two separate folded
  records.
- **Then** `render_block` emits one combined paragraph in the matching case and
  two distinct paragraphs in the differing case.

#### Legacy records without `Wio-Pipeline` fold cleanly

- **Given** commits whose records omit `Wio-Pipeline`.
- **When** `fold_commits` and `render_block` run.
- **Then** `FoldedRecord.pipeline` is `None` and `render_block` emits no
  `Wio-Pipeline` line.

### **AC-5** Exact retired-dependency verification from `Wio-Pipeline`

`wio.next` parses `Wio-Pipeline` onto `EffectiveRecord`, and
`wio contracts check` verifies each retired `depends_on` Work solely against the
`Wio-Pipeline` on the latest fresh effective record of each required
`@dependencies:<action>` target.

Affected interfaces:

```python
# wio.next.history
@dataclass(frozen=True)
class EffectiveRecord:
    commit: str
    work: str
    action: str
    stage: str
    result: str | None
    judge: str | None
    position: int = 0
    pipeline: tuple[str, ...] | None = None


# wio.contracts.ports & wio.next.retired (removes `pipelines` parameter)
class RetiredDeliveryChecker(Protocol):
    def check_action(
        self, work_id: str, action: str, config: Config
    ) -> RetiredOutcome: ...
```

- `wio.contracts.retired.candidate_pipelines` and
  `wio.contracts.checking._CandidateCache` are removed.

#### Per-contract `[actions]` override passes without matching any template

- **Given** a project whose templates all declare
  `deliver = ["build", "review", "confirm"]`, retired Work `aaa111` that
  overrode `[actions] deliver = ["build", "confirm"]` and recorded `build` with
  `Wio-Pipeline: build, confirm`, and active Work `bbb222` with
  `depends_on = ["aaa111"]` requiring `@dependencies:deliver`.
- **When** `wio contracts check` runs.
- **Then** it exits 0 (`The contracts pass.`).

#### Premature retirement of a fuller pipeline fails despite a lighter template

- **Given** a project with both a full template
  (`deliver = ["build", "review", "docs", "docs-review", "confirm"]`) and a
  minimal template (`deliver = ["build", "review", "confirm"]`), retired Work
  `aaa111` with records for `build` and `review` (pass) carrying
  `Wio-Pipeline: build, review, docs, docs-review, confirm`, and active Work
  `bbb222` depending on `aaa111`.
- **When** `wio contracts check` runs.
- **Then** it exits 1 with an error on `bbb222` for `aaa111` and `deliver`
  (`Unsatisfied`), rather than passing against the minimal template.

#### Missing `Wio-Pipeline`, removed config stage, or malformed `Wio-Pipeline` fails

- **Given** active Work `bbb222` depending on retired `aaa111` requiring
  `@dependencies:deliver`:
  1. `aaa111`'s latest fresh `deliver` record omits `Wio-Pipeline`; or
  2. `aaa111`'s latest fresh `deliver` record names a stage absent from current
     `config.stages`; or
  3. `aaa111`'s only `deliver` commit has a malformed `Wio-Pipeline` (skipped by
     `effective_records_from_commits`, leaving either `NoRecords` if no other
     records exist for `aaa111` or `Unsatisfied` if another action's record
     exists).
- **When** `wio contracts check` runs.
- **Then** it exits 1 with an error on `bbb222` for `aaa111` and never falls
  back to candidate template pipelines.

#### Pipeline updated after invalidation uses the latest fresh run

- **Given** retired Work `aaa111` that first delivered `deliver` under
  `Wio-Pipeline: build, review, confirm`, then recorded an invalidating `amend`
  action, and then re-delivered `deliver` under `Wio-Pipeline: build, confirm`
  (recording `build` with `Wio-Pipeline: build, confirm`).
- **When** `wio contracts check` runs for dependent `bbb222`.
- **Then** it resolves `aaa111`'s pipeline from the latest fresh `deliver`
  record (`("build", "confirm")`) and exits 0.

#### Existing gate, revert, invalidation, and zero-record rules hold

- **Given** a retired Work with `Wio-Pipeline` records.
- **When** `wio contracts check` evaluates it.
- **Then** unconfirmed or agent-passed `judge = "human"` gates are bypassed
  regardless of `WIO_AUTO`, agent-judged gates and explicit `fail`/`unknown`
  gate records remain enforced, reverted commits are dropped (and restored on
  revert-of-revert), `invalidated_by` cutoffs reset earlier runs, unknown IDs
  and unborn `HEAD` return `NoRecords`, and zero-record completions never
  satisfy.

### **AC-6** Completion-ref parity, diagnostic wording, and `wio next` preservation

Retired-dependency verification preserves `completion_ref` landing semantics
against the exact recorded pipeline, updates the `Unsatisfied` diagnostic text,
and keeps `wio next` active-only.

Affected interfaces:

```python
# wio.contracts.retired
def retired_dependency_diagnostic(
    work_path: Path,
    dependency_id: str,
    action: str,
    outcome: RetiredOutcome,
) -> Diagnostic | None: ...

# wio.next.state (unchanged active-only behavior)
def evaluate_next(...) -> tuple[NextStep, ...]: ...
```

#### `completion_ref` verifies the exact recorded pipeline

- **Given** an action configured with
  `completion_ref = "refs/remotes/origin/main"` and retired `aaa111` whose
  latest fresh record carries `Wio-Pipeline`.
- **When** `wio contracts check` runs against landed, unlanded, reverted-on-ref,
  and unavailable-ref states.
- **Then** it returns `Satisfied` (exit 0) when matching `(commit, position)`
  evidence for that exact pipeline landed on the ref, `AwaitingRef(ref)` when
  complete at `HEAD` but unlanded or reverted on `ref`, `RefUnavailable(ref)`
  when complete at `HEAD` and `ref` is unreadable, and `Unsatisfied` when
  incomplete at `HEAD`.

#### `Unsatisfied` diagnostic refers to the recorded pipeline

- **Given** `outcome = Unsatisfied()` for `(work_path, "aaa111", "deliver")`.
- **When** `retired_dependency_diagnostic` formats it.
- **Then** the message names `aaa111` and `deliver`, explains that its history
  records do not satisfy `deliver` under its recorded pipeline (no longer
  referring to "current pipelines"), and suggests removing `aaa111` from
  `depends_on` if it was delivered under an older workflow; `NoRecords`,
  `AwaitingRef`, `RefUnavailable`, and `Satisfied` preserve their existing
  output.

#### `wio next` stays active-only for `depends_on`

- **Given** an active Work `bbb222` whose `depends_on` includes a retired or
  absent ID `aaa111` (even when `aaa111` is unsatisfied or unlanded on a
  configured `completion_ref`).
- **When** `wio next` runs.
- **Then** `wio next` ignores the absent ID in `_incomplete_targets` and
  `_scoped_completion_blockers`, matching existing active-only behavior without
  invoking `RetiredDeliveryChecker`.

### **AC-7** Synchronized `wio describe` guidance and repository documentation

`wio describe` and repository documentation match the seven-key `Wio-*` record
format and exact recorded-pipeline retired-dependency verification.

#### `wio describe` stays synchronized in text and JSON

- **Given** the delivered implementation.
- **When** `wio describe`, `wio describe trailers`,
  `wio describe trailers --example`, `wio describe contracts`, and their
  `--json` equivalents run.
- **Then** every record reference, invariant, and example documents
  `Wio-Pipeline` (placement after `Wio-Action`, automatic emission, commit-time
  enforcement, and fold preservation) and states that retired `depends_on` IDs
  are verified against the recorded `Wio-Pipeline` rather than current template
  candidates, and all `tests/tooling/` describe-sync checks pass.

#### Package and concept documentation reflect the delivered behavior

- **Given** the delivered implementation.
- **When** [src/wio/formats/README.md](../../../../src/wio/formats/README.md),
  [src/wio/trailers/README.md](../../../../src/wio/trailers/README.md),
  [src/wio/contracts/README.md](../../../../src/wio/contracts/README.md),
  [src/wio/next/README.md](../../../../src/wio/next/README.md), and
  [docs/concepts.md](../../../../docs/concepts.md) are inspected.
- **Then** each describes the seven record keys (including `Wio-Pipeline`) and
  recorded-pipeline retired-dependency verification with no stale claims of
  candidate-template OR-matching, and `docs/concepts.md` open points remain
  accurate.

## Additional context

- [src/wio/contracts/retired.py](../../../../src/wio/contracts/retired.py) and
  [src/wio/contracts/retired.pyi](../../../../src/wio/contracts/retired.pyi)
  hold the current `candidate_pipelines` helper to remove and
  `retired_dependency_diagnostic` to update.
- [src/wio/contracts/ports.pyi](../../../../src/wio/contracts/ports.pyi)
  declares `RetiredDeliveryChecker` and `TemplateCatalog`.
- [src/wio/next/retired.py](../../../../src/wio/next/retired.py) and
  [src/wio/next/history.py](../../../../src/wio/next/history.py) implement
  retired verification and `EffectiveRecord` parsing.
- [src/wio/formats/rendering.py](../../../../src/wio/formats/rendering.py) and
  [src/wio/formats/records.py](../../../../src/wio/formats/records.py) own
  `KEYS`, `render`, `read`, and `check_shape`.
- [src/wio/trailers/write.py](../../../../src/wio/trailers/write.py),
  [src/wio/trailers/validation.py](../../../../src/wio/trailers/validation.py),
  and [src/wio/trailers/fold.py](../../../../src/wio/trailers/fold.py) own
  record generation, commit-time validation, and PR body folding.
- [tests/acceptance/contracts/test_retired_dependencies.py](../../../../tests/acceptance/contracts/test_retired_dependencies.py)
  and existing `tests/unit/trailers/` / `tests/acceptance/trailers/` fixtures
  currently build 6-key commit records and will need `Wio-Pipeline` added on
  commit-time and retired-dependency fixtures where required.
- [GLOSSARY.md](../../../../GLOSSARY.md) defines `Action`, `Stage preset`,
  `Record`, `Fold`, and `Retire`, establishing `pipeline` as wio's term for an
  action's ordered list of stages.
