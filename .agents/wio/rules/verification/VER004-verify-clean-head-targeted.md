<!-- wio
code = "VER004"
name = "verify-clean-head-targeted"
-->

When `HEAD` already passed `prek`, inspect the committed tree and run only
`make changed` / `make lint FILES="..."` or targeted checks for the reviewed
surface instead of repeating `make check`.

Why: `prek` already ran full lints and fast tests on `HEAD`, so repeating
`make check` duplicates verified work.
