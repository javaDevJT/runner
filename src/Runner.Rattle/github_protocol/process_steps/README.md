# Process results in ordinary steps

A script or Node handler normally awaits a signed code. A nonzero code sets Failed. The script handler also emits an error with the exact code. A plugin requires a zero code, so a nonzero child exit throws into StepsRunner before a successful handler return. The callback path for enabled container hooks returns the numeric context result or zero after a successful hook manager call.

Node additionally checks the force-completion task after WhenAny. If that task is complete, the handler skips awaiting the child, even when the child also finished. This branch is conditional on that observation. Its presence does not establish a live producer of the signal in the pinned runner. A forced completion preserves earlier result and command state.

The cancellation catch in an ordinary step checks both tokens. Step-only cancellation is treated as a timeout and marks Failed. Every other caught cancellation marks Canceled. The [ordinary completion policy](../continue_policy/README.md) merges any command result before applying a supplied continuation rule. The proof keeps an in-flight wait distinct from every terminal result.

The invoker observations assume a successful process launch and object access. The proof starts the callback path after the manager returns. It does not derive a cancellation cause from an integer exit code or model execution exceptions that occur before invocation.
