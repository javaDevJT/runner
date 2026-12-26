# Which record reports a preparation issue?

Setup and top-level action preparation run on tasks. Nested local actions
can prepare children from an embedded context. That context is created
through the job root. The `RunService.FixEmbeddedIssues` flag controls
whether the supplied collector replaces the one inherited from the root.

| Origin | Owner | Extra gate |
| --- | --- | --- |
| Setup or top-level local action | Task | None |
| Nested local action with forwarding | Nearest enclosing task | None |
| Nested local action without forwarding | Job | Job-level annotations enabled |

An embedded context collects the error immediately. Its owner calls
`AddIssue` on each collected issue at completion, after direct issues on
the owner. The count in the model is the number of errors retained by
that owner just before addition or replay. Ten errors exhaust its error
budget independently of the warning and notice budgets. Losing the
annotation need not suppress an earlier log write.

Message selection uses the masked and UTF-16-limited value, with
whitespace classified by the caller. The generic conversion can use
the data fallback. An action preparation infrastructure issue supplies
no such fallback. A blank issue can therefore consume a slot without
producing an annotation. A later generic error from the rethrow is a
separate issue.
