<!-- wio
code = "VER005"
name = "record-agent-gate-commit"
-->

Do not edit repository files during a review; on `fail` or `unknown`, record the
verdict instead of fixing findings yourself. Record one of `pass`, `fail`, or
`unknown` by running `uv run --no-sync wio trailers <work> <action> <stage>
--result <result> --judge agent [--items ID1,ID2] [--cite KEY=<result>]` (using
qualified rule IDs from `--- rules ---` for `--cite`; never hand-type `Wio-*`
lines). Commit with `git commit --allow-empty` using that exact output—unless
completing delivery under `WIO_AUTO`, where the pass commit generates trailers
while the contracts still exist and `git rm`s them in that commit—and return
`<result>`, the commit SHA, and any findings.

Why: Having the fresh gate session generate trailers and commit attributes the
`review` log event to that session and eliminates extra coordinator turns.
