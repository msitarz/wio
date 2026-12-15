# Glossary of `src/wio/describe`

Terms of `wio describe` examples and output delivery. They bind to this
directory and its descendants, and the nearest `GLOSSARY.md` wins. The terms of
the architecture are in the [glossary of `src/wio`](../GLOSSARY.md), and those
of the engine in the [repository glossary](../../../GLOSSARY.md).

| Term | Meaning |
| --- | --- |
| Example | A deterministic, timestamp-free `DescribeExample` (`title`, sample `commands`, and `ExampleFile` entries) rendered by `--example`, whose extracted files and trailers pass `wio`'s live checks ([examples.pyi](examples.pyi)). |
| Size threshold | The UTF-8 byte limit on total rendered `wio describe` output above which a detected harness receives a temporary file path under `$TMPDIR/wio/describe/` (`bundle.size_threshold` when readable, otherwise `4096` bytes). Unlike `wio.context`, where `bundle.size_threshold` defaults to `None` and warns on bundle body size, `wio.describe` uses it for automatic harness file redirection ([delivery.pyi](delivery.pyi)). |
