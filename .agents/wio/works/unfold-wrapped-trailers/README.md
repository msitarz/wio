<!-- wio
id = "5tc1nc"
template = "direct"
roots = ["wio"]
depends_on = []
-->

# Unfold wrapped continuation lines in trailer records

## Purpose

GitHub's squash-merge UI hard-wraps pull request body lines at 72 characters
without indenting continuations, which causes `wio` to reject long `Wio-*`
record paragraphs as invisible instead of reading their values.

## Goals

- `wio.formats.records.read` unfolds RFC 822 whitespace-indented trailer
  continuations under both `scan` and `git` readers and unindented
  continuations after comma-terminated `Wio-*` lines under `scan`.
- All downstream consumers (`check_shape`, `wio trailers check`, `wio trailers
  fold`, and `wio.next.history`) transparently receive unfolded trailer values
  while `wio trailers` and `render` continue emitting single unwrapped lines.
- `wio trailers fold body` recognizes wrapped trailing record paragraphs so
  re-folding strips and replaces them without disturbing prose.
- `wio describe` and repository documentation accurately describe trailer
  continuation unfolding for both `scan` and `git` readers.

## Non-Goals

- Wrapping or folding output lines in `wio.formats.rendering.render`,
  `wio trailers`, or `wio trailers fold block`.
- Supporting unindented continuation lines under the `git` reader, where
  `git interpret-trailers` rejects unindented continuations.
- Supporting unindented continuations after non-`Wio-` trailers or after `Wio-*`
  lines whose accumulated value does not end with a comma.
- Rewriting historical squash-merge commits already on `main`.

## Assumptions

None.

## Mechanisms

- `wio.formats.records` (`read`, `check_shape`, `_as_record`) unfolds
  continuation lines inside candidate record paragraphs before shape checks run.
- `wio.trailers.fold` (`_is_trailing`, `fold_body`) recognizes wrapped trailing
  record paragraphs at the end of a pull request body using the same
  continuation rules as `scan`.
- `wio.trailers.validation` (`validate_record`, `validate_names`) and
  `wio.next.history` (`effective_records_from_commits`) consume unfolded
  `Record` and `Trailer` values from `wio.formats.records.read` without separate
  unfolding logic.
- `wio.describe` (`registry.py`), `src/wio/formats/README.md`,
  `src/wio/trailers/README.md`, and `docs/concepts.md` document wrapped
  continuation handling for `scan` and `git`.

## Constraints

- **Component isolation:** verified statically across `src/wio` and `tests` by
  `tach check`, `wio.formats`, `wio.trailers`, and `wio.next` preserve their
  existing dependency direction and import no sibling components.
- **Deterministic pure parsing:** verified at the unit level in
  `tests/unit/formats/test_records.py` and `tests/unit/trailers/test_fold.py`,
  `read`, `check_shape`, and `fold_body` perform no I/O and produce identical
  results across repeated calls on the same input.
- **Repository quality gates:** verified at the repository level by
  `make check` (`ruff`, `pyrefly`, `complexipy`, `tach`, `jscpd`,
  `check-literals`, `rumdl`, `typos`, `wio check`, and `pytest --cov` at or
  above 95% coverage) and `make slow`.
- **Required vs. provisional design boundaries:** the continuation unfolding
  rules for `scan` and `git`, single-space value joining, preserving the
  opening trailer's `number` and `text`, unwrapped emission by `render`, and
  wrapped trailing-paragraph recognition in `fold_body` are required; private
  helper decomposition inside `wio.formats.records` and `wio.trailers.fold` is
  provisional.

## Acceptance criteria

### **AC-1** Indented RFC 822 continuations unfold under both `scan` and `git`

`wio.formats.records.read` and `check_shape` unfold whitespace-indented
continuation lines inside record paragraphs under both `"scan"` and `"git"`
readers, matching `git interpret-trailers` folding.

Affected interfaces (`wio.formats.records` and `wio.models.records`):

```python
def read(message: str, reader: Reader) -> Reading: ...
def check_shape(message: str, reader: Reader) -> list[Finding]: ...
```

```python
@dataclass(frozen=True)
class Trailer:
    key: str
    value: str
    text: str
    number: int
```

#### Indented continuations on a `Wio-*` trailer unfold cleanly

- **Given** a record paragraph containing a `Wio-*` trailer continued across
  one or more subsequent lines starting with spaces or tabs (for example
  `Wio-Items: AC-1, AC-2,\n  AC-3, AC-4` or `Wio-Work: a1b2c3,\n\td4e5f6`).
- **When** `read` and `check_shape` parse the message under `"scan"` and under
  `"git"`.
- **Then** the continuation lines' leading and trailing spaces/tabs are
  stripped and joined onto the preceding trailer's value with a single space
  (`" "`, or directly when the opening line had no value after `:`),
  `Trailer.number` and `Trailer.text` remain the opening line's 1-based line
  number and raw line text, `reading.rejected` is empty, and `check_shape`
  returns no findings.

#### Indented continuations on a non-`Wio-` trailer do not break the paragraph

- **Given** a record paragraph containing `Wio-*` trailers alongside a
  non-`Wio-` trailer whose value wraps onto an indented continuation line (for
  example `Signed-off-by: Alice\n  <alice@example.com>`).
- **When** `read` and `check_shape` parse the message under `"scan"` and under
  `"git"`.
- **Then** the paragraph is accepted as a record, only the `Wio-*` trailers are
  included in `Record.trailers`, and `check_shape` returns no findings.

#### A leading indented line with no preceding trailer rejects the paragraph

- **Given** a paragraph whose first non-dropped line starts with spaces or tabs
  followed by `Wio-*` lines.
- **When** `read` and `check_shape` parse the message under `"scan"` and under
  `"git"`.
- **Then** the paragraph is not taken as a record and each `Wio-*` line in it
  is reported as `invisible`.

#### Comment lines under `scan` remain ignored without disrupting continuations

- **Given** a record paragraph containing a `#` comment line alongside an
  indented continuation line.
- **When** `read` parses the message under `"scan"` versus `"git"`.
- **Then** `"scan"` ignores the `#` line and unfolds the record cleanly, while
  `"git"` does not ignore `#` and rejects the paragraph's `Wio-*` lines as
  `invisible`.

### **AC-2** Unindented comma-terminated continuations unfold under `scan` only

`wio.formats.records.read` and `check_shape` unfold unindented continuation
lines that follow a comma-terminated `Wio-*` trailer under `"scan"` (matching
GitHub's 72-column squash-merge wrapping) while rejecting them under `"git"`.

Affected interfaces (`wio.formats.records`):

```python
def read(message: str, reader: Reader) -> Reading: ...
def check_shape(message: str, reader: Reader) -> list[Finding]: ...
```

#### Single- and multi-line unindented comma wraps unfold under `scan`

- **Given** a record paragraph in which a `Wio-*` trailer wraps across two or
  more lines at column 0 with each non-final line ending in `,` (for example
  `Wio-Items: AC-1, AC-2,\nAC-3, AC-4,\nAC-5` or a 3-line wrapped `Wio-Work`
  list).
- **When** `read` and `check_shape` parse the message under `"scan"`.
- **Then** each unindented continuation line's leading and trailing spaces/tabs
  are stripped and joined onto the open trailer's value with `" "`,
  `Trailer.number` and `Trailer.text` remain the opening line's line number and
  text, `reading.rejected` is empty, and `check_shape` returns no findings.

#### Unindented comma wraps stay rejected under `git`

- **Given** the same paragraph with an unindented continuation line after a
  comma-terminated `Wio-*` trailer.
- **When** `read` and `check_shape` parse the message under `"git"`.
- **Then** the paragraph is not taken as a record and each `Wio-*` line in it
  is reported as `invisible`.

#### A subsequent `Key: value` line starts a new trailer instead of continuing

- **Given** a record paragraph with a genuine trailing comma followed by
  another trailer line (for example `Wio-Items: AC-1,\nWio-Stage: build`).
- **When** `read` and `check_shape` parse the message under `"scan"`.
- **Then** `Wio-Stage: build` is parsed as its own trailer rather than appended
  to `Wio-Items`, and `check_shape` reports a `malformed` finding on
  `Wio-Items` at its opening line number.

#### Non-comma lines and non-`Wio-` trailers never absorb unindented lines

- **Given** a paragraph containing either a `Wio-*` line not ending in `,`
  followed by an unindented non-trailer line (for example
  `Wio-Stage: architecture\nFixes the login bug`) or a non-`Wio-` trailer
  ending in `,` followed by an unindented non-trailer line alongside `Wio-*`
  lines.
- **When** `read` and `check_shape` parse the message under `"scan"`.
- **Then** the paragraph is rejected and each `Wio-*` line in it is reported as
  `invisible`.

#### Malformed unfolded values report at the opening trailer line

- **Given** a wrapped `Wio-*` trailer whose unfolded value breaks that key's
  grammar (for example a repeated Work id across wrapped lines, an invalid
  comma separator without space, or whitespace inside an item id).
- **When** `check_shape` parses the message under `"scan"`.
- **Then** `check_shape` returns a `malformed` finding naming that key with
  `Finding.number` and `Finding.line` pointing to the trailer's opening line.

### **AC-3** Downstream consumers and `fold` handle wrapped records cleanly

`wio trailers check`, `wio trailers fold`, and `wio.next.history` operate on
unfolded continuation records seamlessly while `render` and `fold block` keep
emitting single unwrapped lines.

Affected interfaces (`wio.formats.rendering`, `wio.trailers.fold`, and
`wio.next.history`):

```python
def render(fields: Mapping[str, str]) -> str: ...
def fold_commits(commits: Sequence[Commit], reader: Reader) -> Folded: ...
def fold_body(body: str, folded: Folded) -> str | None: ...
def effective_records_from_commits(
    commits: Sequence[Commit], reader: Reader
) -> tuple[EffectiveRecord, ...]: ...
```

#### `wio trailers check` accepts valid wrapped continuations in both modes

- **Given** a valid commit message whose `Wio-Items` or `Wio-Work` trailer is
  wrapped with an indented continuation (under `"scan"` or `"git"`) or an
  unindented comma-terminated continuation (under `"scan"`).
- **When** `wio trailers check` runs both with and without `--require`.
- **Then** both invocations exit `0` with no errors or warnings.

#### `wio trailers fold` unfolds commits and strips wrapped trailing records

- **Given** commits containing wrapped `Wio-*` records and a pull request body
  ending with wrapped `Wio-*` record paragraphs (using either indented
  continuations or unindented comma-terminated `Wio-*` continuations).
- **When** `fold_commits` folds the commits and `fold_body` updates the body.
- **Then** `fold_commits` preserves the complete unfolded lists, `render_block`
  emits each trailer on a single unwrapped line, and `fold_body` strips and
  replaces the wrapped trailing record paragraphs while leaving prose and
  non-trailing paragraphs untouched.

#### `wio.next.history` reads unfolded records from wrapped squash commits

- **Given** a commit message whose `Wio-Work` and `Wio-Items` trailers wrap
  across multiple lines at column 0 after commas (matching GitHub squash-merge
  output).
- **When** `effective_records_from_commits` reads the commit under `"scan"`.
- **Then** it emits an `EffectiveRecord` for every listed Work id with the
  complete unfolded record fields.

### **AC-4** `wio describe` and repository documentation match continuation unfolding

`wio describe` guidance and repository documentation accurately state how
wrapped trailer continuations are read and emitted.

- `wio describe` (`trailers` guidance in `src/wio/describe/registry.py`) states
  that `scan` unfolds both indented RFC 822 continuations and unindented
  continuations after comma-terminated `Wio-*` lines, that `git` unfolds only
  indented continuations, and that `wio trailers` emits single unwrapped lines.
- [src/wio/formats/README.md](../../../../src/wio/formats/README.md),
  [src/wio/trailers/README.md](../../../../src/wio/trailers/README.md), and
  [docs/concepts.md](../../../../docs/concepts.md) (`Records` and
  `Reading records`) document these continuation rules, note wrapped trailing
  paragraph recognition in `wio trailers fold body`, and remove the outdated
  statement in `docs/concepts.md` that `scan` rejects wrapped values inside a
  record paragraph.
