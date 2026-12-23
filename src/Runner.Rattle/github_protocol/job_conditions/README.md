# Conditions before reporting a skipped or failed step

The worker receives a condition from the job message or an action. This
model covers the implicit success predicate applied by the template
converter. It assumes a successful parse. Blank input and a null syntax
tree default to success. A function anywhere in a parsed expression can
suppress the implicit predicate. Text such as `'always()'` contributes no
function node.

The C# parsers preserve the spelling of the function identifier. The
converter compares these four names case-insensitively. For ASCII
identifiers the proof performs the lowercasing before the classifier,
as [the worker parser](../../src/expressions.rt) does. The
status check distinguishes the job from a composite action's main stage.
For a missing status, or a failed action-status conversion, the relevant
default is success. Cancellation consults the job even inside a composite.
An ordinary function is outside this predicate evaluator, represented by
`None`. An explicit predicate allows evaluation after a failed step. It
does not force that evaluation to succeed.

The input describes parsed function nodes and observed statuses. Validation
of expression text, action status propagation through scopes, and the
execution of an arbitrary expression remain separate obligations.
