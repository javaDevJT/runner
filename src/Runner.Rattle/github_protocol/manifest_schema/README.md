# Reading a prefix of an action mapping

Supply the fresh literal keys that reached schema matching so far, then one new literal key and the reader's comparisons with earlier names. The result describes how to handle the new value and what the reader would check if the mapping ended at that point. There are no unresolved expression keys in this scope. The [candidate algorithm](../template_candidates/README.md) works for arbitrary prefixes. A failed lookup has an empty intersection but leaves the prior owners intact for further diagnostics.

| Input in order | Next value | If the map ended there |
| --- | --- | --- |
| Root `RUNS` | Loose property ignored by the converter | Check the root |
| `using` | Nonempty string | Three owners remain |
| `using`, `pre-if` | Nonempty string | Container and Node remain |
| `using`, `steps` | Step sequence | Check composite |
| `using`, `plugin` | Unexpected, skip | Three owners remain |
| `plugin`, `using` | Unexpected, skip | Check plugin |
| `main`, `MAIN` | Duplicate, skip | Check Node |

Checking an owner still leaves its required fields and collected errors to the reader. No property in these four `runs` mappings is individually marked required. Handler conversion checks additional requirements. Both `pre-if` and `post-if` require nonempty string literals. Explicit empty strings can have a defined conversion result even though the reader records an error. The string check assumes conversion to a literal has already happened.

The original reader can return a partial mapping and continue producing diagnostics after a skipped value. Its error collection still fails the load. A worker that rejects the first schema error can agree on rejection while differing in the number or content of later messages.
