<!-- wio
code = "VER001"
name = "iterate-with-targeted-checks"
-->

Iterate with the single failing tool (`uv run --no-sync ruff check <files>`,
`complexipy <files>`, `pyrefly check`, `jscpd src tests`, `pytest -q <path>`),
`make lint FILES="..."`, or `make changed` (`BASE=origin/main` in worktrees when
local `main` lags), never full `make lint` or `make check` loops, never pairing
`make changed` with individual tools, and never re-running `make changed` for a
single-tool fix. Split helpers upfront against `pyproject.toml` caps (`E501=88`,
`C901=10`, `max-statements=20`, `complexipy=7`). Let `git commit` (`prek`) be
the final full-lint and `pytest --cov` gate instead of running broad test
suites immediately before committing; after `make check` or `prek` passes fast
tests, run matching slow tests once in a single batched
`pytest -q -m slow -n auto <targets>` call (including matching
`tests/integration/` files alongside `tests/acceptance/`), never
`pytest -m ""`. Before committing stub-heavy stages, run
`uv run --no-sync jscpd src tests` once to catch duplicate stubs early.

Why: Whole-repo check loops, serial slow runs, and `-m ""` re-runs waste
minutes and high-context turns when scoped `prek` and targeted tools catch the
same issues.
