<!-- wio
code = "VER002"
name = "review-implementation-once"
-->

Verify `HEAD` by running `make check` and targeted `pytest -m slow <tests>`
once; never re-run fast `pytest` separately or use `pytest -m ""`.

Why: `make check` already runs all lints and fast tests with coverage, so extra
`pytest` or `-m ""` runs duplicate verified checks.
