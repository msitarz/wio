<!-- wio
code = "VER002"
name = "review-implementation-once"
-->

Verify `HEAD` by running `make check` and a single batched
`pytest -q -m slow -n auto <tests>` call (including matching
`tests/integration/` files alongside `tests/acceptance/`) once; never re-run
fast `pytest` separately or use `pytest -m ""`.

Why: `make check` already runs all lints and fast tests with coverage, and
`-n auto` plus `tests/integration/` targeting avoids serial slow runs and
missed failures.
