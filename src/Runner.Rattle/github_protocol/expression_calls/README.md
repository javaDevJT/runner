# Expression names and registration

The parser restricts keywords to ASCII letters and underscore at the start. It also permits decimal digits and hyphens after the first character. Both SDK registries match names case-insensitively. The production resolver shares the [status classifier](../job_conditions/README.md) and returns one of eight ordinary functions, a status predicate, `hashFiles` or an unknown call. The mapping concerns an observed function name, after tokenization. The spelling of the original token survives on the syntax tree.

| Caller | Status and hash functions | Unknown name |
| --- | --- | --- |
| Step and composite worker contexts | Implementations supplied at step start | Parse error |
| Legacy pipeline evaluator with an absent extension | Fills that extension with a null-returning function accepting zero to Int32.MaxValue parameters | Parse error |
| Syntax-only validation | No extensions. Accept as a placeholder. | Accept as a placeholder. |

The eight SDK functions always win lookup, including during syntax-only validation. The compatibility filler skips evaluation of all arguments. A parser placeholder has no evaluation in this model. Converter-specific dummy functions can have narrower arities. Use the [call limits](../expression_limits/README.md) for the actual step registrations.

`within_limit` takes the .NET string length in UTF-16 code units. The 21,000-unit bound is checked as the parse context is created, including syntax-only calls.
