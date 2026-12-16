# Glossary of `src/wio/describe`

Terms of `wio describe` examples and output delivery. They bind to this
directory and its descendants, and the nearest `GLOSSARY.md` wins. The terms of
the architecture are in the [glossary of `src/wio`](../GLOSSARY.md), and those
of the engine in the [repository glossary](../../../GLOSSARY.md).

| Term | Meaning |
| --- | --- |
| Example | A deterministic, timestamp-free `DescribeExample` (`title`, sample `commands`, and `ExampleFile` entries) rendered by `--example`, whose extracted files and trailers pass `wio`'s live checks ([examples.pyi](examples.pyi)). |
| Size threshold | The [effective threshold](../GLOSSARY.md) applied to total rendered `wio describe` UTF-8 output bytes above which a detected harness receives a temporary file path under `$TMPDIR/wio/describe/`, resolved from best-effort [`DescribeSettings`](delivery.pyi) via the [shared delivery policy](../formats/delivery.pyi). |
