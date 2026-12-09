# Glossary of `src/wio/contracts`

Terms of finding, relating and creating Works. They bind to this directory and
its descendants, and the nearest `GLOSSARY.md` wins. The terms of the
architecture are in the [glossary of `src/wio`](../GLOSSARY.md) and those of the
engine in the [repository glossary](../../../GLOSSARY.md).

| Term | Meaning |
| --- | --- |
| Template catalog | The port that `wio.contracts` declares to find a template by name, ask whether `wio templates check` rejects it, and list valid templates. `wio.templates` satisfies it and `wio.cli` wires it, so the component reaches the templates without importing them. |
| Left out | A file that discovery could not identify as a Work, and so reports with one error: one that cannot be read or decoded, a block that cannot be read, a marker of an unknown version, or an `id` that is missing, not a string or empty. A marked file that a nesting collision excludes, and that has no such error, is excluded and not left out. |
| Excluded | A marked file that the nesting rules remove from the Works without it being left out: one of the files of a directory that holds two or more, or one directly in the Works directory. A file that is both is left out. |
| Incomplete tree | A tree in which a Work is left out, a collision excluded files, a marked file sits directly in the Works directory, or the Works directory cannot be walked, so that a command may not trust it to hold every Work. A wrong optional field and a shared id do not make it so. |
| Implicit dependency | The wait of a parent for each of its children. No `depends_on` lists it, and it counts as an edge of the dependency graph, so a cycle through a parent is found. |
| Dependents of a Work | The Works that list its id in `depends_on`. A parent that waits for the Work as its child is not one. |
| Slug | The name of a Work's directory: lowercase letters and digits joined by single `-`, given by `--slug` as written or derived from a title. It is not the Work's id, which is six random characters. |
| Resolved actions of a Work | Its actions after its own `[actions]` replace those of its template, or of the config's `[works.defaults.actions]` when it names no template, an empty list removing the action, as [Where the pipeline comes from](../../../docs/concepts.md#where-the-pipeline-comes-from) says. |
| Carried key | A key of an existing Work that its skeleton has: `id` and `depends_on` always, and the keys that `--keep` names. A key that the Work has and the skeleton does not is not carried, and the note names it. |
| Section of a contract | A `##` heading of its body with what follows it up to the next heading of level 1 or 2. A heading deeper than level 2 belongs to a section and is free. |
| Resolved view | A Work's own contract followed by the inherited sections of its ancestors, each ancestor under a `## Inherited from: <title> (<id>)` heading, nearest first. |
| Inherited section | A `##` section of an ancestor that the directive source of that ancestor marks `inherit`, and every section whose heading text matches a marked one passes, so a repeated section passes each time. |
| Directive source | The template an ancestor names, or its own headings when it names none, which says what the ancestor passes on. |
