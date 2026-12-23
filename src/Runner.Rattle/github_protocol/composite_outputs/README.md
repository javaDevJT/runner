# Composite output processing

The handler reinstalls its inputs and its [child steps scope](../composite_scope/README.md) on the enclosing execution context. It evaluates the whole output mapping before the first assignment. This happens after a normally returned child loop, even if [that loop stopped](../composite_execution/README.md) on a failed condition. An exception escaping the loop or a template failure leaves no new assignments.

The handler then visits the evaluated dictionary. A definition without `value` does nothing. A present value must be a string. Each accepted string uses the ordinary parent `SetOutput` path, including its generated-name filter. A later invalid definition fails the action and preserves earlier successful writes. These defensive shape checks are independent of which malformed definitions earlier template validation can admit.

Rows provide the key text and the matching spelling, comparer and value IDs used by the [dictionary](../step_dictionary/README.md). Evaluation, schema validation and constructing those observations stay with the caller. The proof describes output assignment and the enclosing result, before any continuation on that enclosing action.
