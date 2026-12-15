<!-- wio
code = "VER001"
name = "iterate-with-targeted-checks"
-->

Iterate with `make changed` (pass `BASE=origin/main` in worktrees when local
`main` lags), `make lint FILES="..."`, or targeted single tools
(`uv run --no-sync ruff check <files>`, `complexipy <files>`, `pyrefly check`,
`jscpd src tests`, `pytest <path>`), never full `make lint` or `make check`
loops. Split helpers upfront against `pyproject.toml` caps (`E501=88`,
`C901=10`, `max-statements=20`, `complexipy=7`). After `make check` or `prek`
passes fast tests, run only `pytest -m slow <targets>` if slow tests apply,
never `pytest -m ""`.

Why: Whole-repo check loops and `-m ""` re-runs waste minutes and high-context
turns when scoped `prek` and targeted tools catch the same issues.
