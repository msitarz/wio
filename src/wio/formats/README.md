# `wio.formats`

The single home for file-format parsing, validation, and deterministic
rendering across all `wio` commands.

## Package invariants

- **Library boundary.** `tomllib`, `tomlkit`, `markdown-it-py`, and `difflib`
  are imported only inside this package (enforced by `tach.toml` and tooling
  tests).
- **Deterministic output.** Every renderer sorts its keys and items and emits
  no timestamps (except event log lines).

## The TOML decoder

[`toml.py`](toml.py) wraps `tomllib` so every caller gets uniform line/column
diagnostics instead of raw `TOMLDecodeError` exceptions.

## Event log lines

[`event_lines.py`](event_lines.py) encodes and decodes versioned (`v = 1`)
JSON-lines events shared by `wio context`, `wio trailers --result`, and
`wio log`. Optional envelope fields (including `parent` and `root`) are
omitted when `None` and preserved verbatim when present (including empty
strings), so historical `v = 1` lines without `"root"` decode cleanly with
`root=None` and without incrementing `skipped`; if present, a non-string
`"root"` (or `"parent"`) rejects the line and counts it in `skipped` (covered
by [event-line unit tests](../../../tests/unit/formats/test_event_lines.py)).

## The directive grammar

[`directives.py`](directives.py) owns the directive table and parser used by
`wio templates directives`, `wio templates check`, and `wio contracts check`.

## Shared schema vocabulary

[`schema.py`](schema.py) holds immutable format keys, delimiters, and special
tokens shared by their owning components and `wio.describe`. Keeping them here
lets the offline reference tables follow the formats without importing sibling
components or duplicating their schema constants.

## The grammar of a reference and the wording of messages

[`grammar.py`](grammar.py) and [`wording.py`](wording.py) parse rule and preset
references (`ruleset`, `ruleset.FAM`, `ruleset.FAM001`, `ruleset.preset`) and
own their error wording.

## The items of a section

[`items.py`](items.py) extracts item ids from contract sections so
`wio contracts check` and `wio trailers` agree on what counts as an item id.

## Editing contract metadata

[`skeleton.py`](skeleton.py) and [`setkeys.py`](setkeys.py) prepare template
skeletons and edit metadata blocks with `tomlkit` without disturbing the body.

## The records of a message

[`records.py`](records.py) (specified by [`records.pyi`](records.pyi))
implements the `scan` and `git` trailer readers and `check_shape`;
[`rendering.py`](rendering.py) (specified by [`rendering.pyi`](rendering.pyi))
implements `render`, which always emits single unwrapped `Key: value` lines
(never wrapping output). Canonical key order places `Wio-Pipeline` immediately
after `Wio-Action`; `check_shape` keeps `Wio-Pipeline` optional on Work records
so historical records stay valid while rejecting malformed values and
`Wio-Pipeline` on `Wio-Work: none`. See
[Records](../../../docs/concepts.md#records) and
[Reading records](../../../docs/concepts.md#reading-records) for the message
format and reader model, and
[record unit tests](../../../tests/unit/formats/test_records.py) for edge
cases.

- **Continuation unfolding.** Inside candidate record paragraphs, both `scan`
  and `git` unfold RFC 822 space- or tab-indented continuation lines for any
  preceding trailer (matching `git interpret-trailers`). `scan` also unfolds
  unindented non-trailer lines after a comma-terminated `Wio-*` trailer so
  GitHub's 72-column squash-merge wrapping stays readable; `git` rejects
  unindented continuations.
- **Boundaries and diagnostics.** A subsequent `Key: value` line always starts a
  new trailer, non-`Wio-` trailers and non-comma-terminated `Wio-*` lines never
  absorb unindented lines, and a leading indented line with no preceding trailer
  rejects the paragraph. Continuations strip leading and trailing spaces/tabs,
  join with a single space (or directly when the opening value is empty), and
  keep the opening trailer's line number and raw line text so diagnostics point
  at the opening line.
- **Shared paragraph parser.** `read_paragraph` exposes the single-paragraph
  unfolding rule so [`wio.trailers.fold`](../trailers/README.md) recognizes
  wrapped trailing record paragraphs using the same `scan` rules without
  duplicating parsing logic.

## The hash of a rule file

[`digest.py`](digest.py) computes the deterministic SHA-256 content hash of a
rule file for `context` and `review` events.

## The layout of blocks

[`blocks.py`](blocks.py) formats indented multi-line text blocks shared by
`wio contracts list` and `wio rules list`.

## Shared delivery policy

[`delivery.py`](delivery.py) (specified by [`delivery.pyi`](delivery.pyi)) owns
harness detection, threshold precedence, delivery-target selection, and the
mutually exclusive `--output [<path>]` / `--inline` CLI options shared by
`wio context` and `wio describe`. Keeping this policy in `wio.formats` lets both
components enforce identical harness delivery semantics while respecting the
[component dependency direction](../README.md#dependency-direction) (components
never import each other).

- **Single `4096`-byte fallback.** `DEFAULT_SIZE_THRESHOLD` stays below inline
  `stdout` truncation caps across supported harnesses (Antigravity, Claude Code,
  Codex) without introducing distinct built-in default thresholds in
  [`Config.harnesses`](../models/config.py); projects override per harness under
  `[bundle.harnesses.<name>]`.
- **Silent, side-effect-free resolution.** `resolve_delivery_thresholds` matches
  [`wio.log.identify`](../log/README.md#harness-session) session-variable
  presence and `WIO_PREFER_HARNESS` / top-level `prefer_harness` preference
  semantics
  without emitting warnings or writing clone log events, so offline commands
  such as `wio describe` can share it safely.
- **Conservative multi-harness fallback.** When multiple harnesses match with no
  resolving preference, choosing the minimum across matched harnesses keeps
  automatic file delivery below the tightest active harness cap. See
  [configured threshold](../GLOSSARY.md) and
  [effective threshold](../GLOSSARY.md) for the distinction between inline
  warning limits and auto-delivery limits, and
  [delivery unit tests](../../../tests/unit/formats/test_delivery.py) for edge
  cases.
- **Auto-spill `note:` cue.** Automatic harness redirection marks
  [`TempFileTarget(auto=True)`](delivery.pyi) so both commands emit the same
  one-line `note:` on `stderr` through [`spill_note`](delivery.pyi) (never
  `warning:` or `error:`, keeping warning classifiers and `wio describe`'s
  no-warning guarantee intact), while bare `--output`, explicit
  `--output <path>`, inline output, and failed writes emit no spill note and
  `stdout` stays strictly the path on file delivery.

```mermaid
flowchart LR
    ctx_in["Validated Bundle, harnesses, and prefer_harness (wio.context)"]
    desc_in["Best-effort Bundle, harnesses, and prefer_harness (wio.describe)"]
    env["Environment.get"]
    pol["wio.formats.delivery: thresholds, target, spill_note, CLI options"]
    ctx_out["wio.context: temp/explicit file (auto note) or inline + size_warning"]
    desc_out["wio.describe: temp/explicit file (auto note) or inline"]
    ctx_in --> pol
    desc_in --> pol
    env --> pol
    pol --> ctx_out
    pol --> desc_out
```

## Active harness resolution

[`delivery.py`](delivery.py) (specified by [`delivery.pyi`](delivery.pyi)) also
provides `resolve_active_harness`, matching
[`wio.log.identify`](../log/README.md#harness-session) session-variable
presence and `WIO_PREFER_HARNESS` / top-level `prefer_harness` precedence
silently and
without side effects. Sharing it here lets `resolve_stage_settings` and
[`wio.init`](../init/README.md) select a single active harness identically
without duplicating detection or importing across components.

## Stage settings resolution

[`delivery.py`](delivery.py) (specified by [`delivery.pyi`](delivery.pyi)) also
provides `ResolvedStage` and `resolve_stage_settings` so `wio next` and
`wio context` resolve per-harness `session` and `next_metadata` overrides from
[`Stage.harnesses`](../models/config.py) with the same silent, side-effect-free
top-level `harnesses`, `WIO_PREFER_HARNESS`, and `prefer_harness` selection
semantics and without cross-component imports. Empty-string `next_metadata`
(`""`) clears stage defaults to `None`, and unmatched or ambiguous environments
fall back to stage top-level defaults (see [`delivery.pyi`](delivery.pyi) for
the resolution guarantees and
[delivery unit tests](../../../tests/unit/formats/test_delivery.py) for edge
cases).

## Modules

See [`src/wio/formats/`](.) and
[unit tests](../../../tests/unit/formats/) for per-module docstrings and cases.
