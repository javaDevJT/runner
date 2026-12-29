# Evaluation after argument conversion

All twelve workflow comparison methods prepare arguments in the same
order. A failing [token conversion](../shadow_token/README.md) prevents
[context conversion](../shadow_context/README.md). A context error
prevents [function transfer](../shadow_functions/README.md). Any of
these failures prevents the modern evaluator call.

The wrapper invokes the comparison delegate even after a legacy error.
The delegate includes the conversions, so a conversion error is treated
as an evaluator exception. A method comparer throwing is a different
event. Only a mismatch can be suppressed when job cancellation begins
between checks. The [per-family flag](../comparison_policy/README.md)
is applied later.

The proof starts after successful wrapper setup. It uses observed
serializer and invocation faults, and takes equality of exceptions or
method results from the appropriate comparator. It assumes successful
tracing and reporting, returning the original result or propagating its
original exception. It does not establish which implementation a
different evaluator factory selects.
