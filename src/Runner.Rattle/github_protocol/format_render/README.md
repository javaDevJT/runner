# Demand and repeated output costs

Call `apply` on the UTF-16 template after evaluating the first expression. The remaining argument array contains the outcome that each slot would produce on demand. A present number is the UTF-16 length of the converted string. An absent value at a declared position represents a conversion or evaluation exception. Supplying these observations has no side effects. Only indices in the returned read sequence are demanded, in that order, including the lookup which threw.

The proof composes [syntax](../format_scan/README.md), [literal accounting](../format_literals/README.md), [the production phase and cost decisions](../format_policy/README.md) and [the cache history](../expression_format/README.md). Syntax, range or literal budget failure prevents all lazy reads. Execution caches the converted argument on first use. It can then reject a nonempty specifier or exceed the counter. An empty substitution costs nothing. A cached nonempty value is charged on every occurrence.

For example, `{0}{0}` with a converted width of 2,621,427 consumes exactly 10 MiB in two fragments with one lookup. The model records the result of the format builder's private counter. The template's own memory accounting, actual expression side effects and string conversion are separate.
