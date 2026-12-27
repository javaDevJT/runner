# Diagnostic trigger and reporting

The worker reads `ACTIONS_RUNNER_DEBUG` through its job variable parser. The job key has priority by presence. A missing key can be filled from a string in the `vars` dictionary. A Boolean context value is not a string. The caller supplies Boolean.TryParse's trimmed input for the chosen value. [Secret handling](../variable_secrets/README.md) separately accounts for the debug names.

The opening notice and service lookup run outside the inner try block. An exception there reaches the outer finalization handler, which logs the exception message and skips later cleanup in that try body. Failures inside the diagnostic method or while printing its completion notice reach the inner handler. A successful warning allows cleanup to proceed. Failure to report the warning also reaches the outer handler.

Neither catch assigns a new job conclusion. The final debugger and context-completion calls remain in the outer finally block. These decisions describe ordinary exceptions with functioning trace and outer reporting. A completion notice indicates that queue submission returned. The independent upload handlers may skip or fail later.
