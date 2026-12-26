# Custom image conditions

The primary converter passes `isJob = false`. The second converter has its own snapshot context. Both supply the same ten named values and five extension functions. The [schema requirements](../template_requirements/README.md) exclude secrets from this key.

The converters first handle empty conditions. A parse error adds a validation error. A successful parse with no node falls back to `success()`. A status function anywhere in the tree preserves the text. Other nonempty expressions receive a success guard with parentheses. A string literal containing `always()` cannot suppress that guard.

The status contract links to the [post-step job status](../job_conditions/README.md). The parse tree, host whitespace test and general expression result are observations. The arity decision concerns the five extensions, separate from [built-ins](../expression_limits/README.md).
