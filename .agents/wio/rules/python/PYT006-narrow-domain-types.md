<!-- wio
code = "PYT006"
name = "narrow-domain-types"
-->

Keep `object` confined to dynamic codec, reflection, and stdlib boundaries; use
generics or `Collection`/`Container` elsewhere, and model closed string or
integer vocabularies as `Literal` types instead of plain `str` or `int`.

Why: Narrow domain types turn typos and mismatched variants into static type
errors without adding runtime checks.
