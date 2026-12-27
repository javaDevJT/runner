# Which frame is inspectable

Frame 1 is the current execution context. A step context takes priority over a job context. Completed steps have labels and line numbers but no live context. A request for scopes on a completed frame returns a successful empty list.

There is a difference between a missing argument object and an empty one. With no arguments the scopes handler defaults to frame 1. With an empty object its non-nullable frame ID is zero. Evaluation instead has a nullable ID and uses frame 1 in both cases.

The variables handler always selects the current context. It reads only the reference and ignores filter, offset and count. [Scope selection](../dap_scopes/README.md) then resolves the reference. A successful handler uses the same [response correlation](../dap_exchange/README.md) even for an empty list or an evaluation error represented as text. Conversion exceptions follow the general request handler.
