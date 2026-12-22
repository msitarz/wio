# `wio.trailers`

The component behind `wio trailers` (write, `none`, `check`, `fold`). Concepts
and the `Wio-*` record format live in
[docs/concepts.md](../../../docs/concepts.md#records).

## Package invariants

- **Shared shape check.** Commit-time (`check --require`), post-hoc (`check`),
  and write paths all share the record parser and shape validation in
  [`wio.formats`](../formats/README.md#the-records-of-a-message).
- **Automatic `Wio-Pipeline` emission.** The write path
  ([`write.pyi`](write.pyi)) resolves the Work's action pipeline automatically
  and emits `Wio-Pipeline` immediately after `Wio-Action` with no manual CLI
  flag; when the Work lacks that action, it omits `Wio-Pipeline` with the
  missing-action warning. `TrailersReviewChecker.check` attaches `Wio-Pipeline`
  internally so `wio log review` needs no pipeline argument.
- **Commit-time vs. post-hoc strictness.** `check --require`
  ([`validation.pyi`](validation.pyi)) fails on missing records (except merge,
  revert, reapply, fixup, and squash commits; `amend!` is checked), missing or
  mismatched `Wio-Pipeline` (validating retirement commits against `HEAD`),
  undeclared stage names in `Wio-Pipeline`, unknown names, or hidden `Wio-`
  lines. Plain `check` only enforces shape, tolerates omitted `Wio-Pipeline`,
  and warns on names absent from the current config so old commits stay valid.
- **Unfolded reads, unwrapped writes.** `check`, `fold`, and downstream
  consumers receive unfolded continuation values from
  [`wio.formats.records`](../formats/README.md#the-records-of-a-message) without
  separate unfolding logic. `wio trailers` and `fold block` emit single
  unwrapped lines via [`wio.formats.rendering`](../formats/rendering.py), while
  `fold body` ([`fold.py`](fold.py)) recognizes wrapped trailing record
  paragraphs under `scan` continuation rules (`read_paragraph` with
  `unindented_comma=True`) so re-folding strips and replaces them without
  disturbing prose.
- **Pipeline-preserving fold.** [`fold.pyi`](fold.pyi) carries `Wio-Pipeline`
  onto folded records (keeping the later pipeline on consecutive same-stage
  merges) and merges adjacent Works only when their `Wio-Pipeline` values match,
  so history-based retired-dependency checks stay faithful after squash merges.
- **Gate reviews in one step.** Passing `--result` on a gate stage validates
  the result against `gates.results`, finds the reviewed commit by walking back
  past pure gate commits, emits `Wio-Judge` (`agent` by default), and appends a
  `review` event via the
  [log sink](../log/README.md#appending-an-event) using
  [`RuleSelector`](../rules/README.md#the-rule-selector) for rule hashes.

## Modules

- Write & gate review: [`write.py`](write.py), [`nowork.py`](nowork.py),
  [`gate.py`](gate.py), [`reviewed.py`](reviewed.py),
  [`validation.py`](validation.py).
- Check & fold: [`check.py`](check.py), [`later.py`](later.py),
  [`fold.py`](fold.py), [`report.py`](report.py), [`errors.py`](errors.py).
- Entry, ports & tests: [`command.py`](command.py), [`ports.pyi`](ports.pyi),
  [unit tests](../../../tests/unit/trailers/).
