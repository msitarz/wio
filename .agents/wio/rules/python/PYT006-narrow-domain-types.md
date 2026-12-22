<!-- wio
code = "PYT006"
name = "narrow-domain-types"
-->

Keep `object` confined to dynamic codec, reflection, and stdlib boundaries; use
generics or `Collection`/`Container` elsewhere. Model closed string or integer
vocabularies as named `Literal` type aliases instead of plain `str` or `int`,
and reuse them instead of repeating inline `Literal` or union types.

Why: Narrow, named domain types turn typos and mismatched variants into static
type errors without adding runtime checks.
