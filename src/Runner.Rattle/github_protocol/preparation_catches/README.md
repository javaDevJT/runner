# Which preparation failures are infrastructure issues?

The input to each decision is an observed failed operation. The
[retry model](../action_failures/README.md) distinguishes pending
attempts and terminal classifications. Only a terminal exception that
reaches a [matching catch](../preparation_issues/README.md) produces
one of the three action categories.

* A typed unresolvable reference bypasses the wrapper. A typed
  non-retryable failure can select the wrapper immediately.
* HTTP 403 and 404 both stop the transfer retry loop. Access denied
  escapes unchanged. The missing archive can be wrapped.
* A nonzero tar exit and a successful extraction containing multiple
  directories take different failure paths.

The model uses one-based attempts and the worker's cancellation
observation. Its category output covers only these outer catches.
A missing category allows ordinary failures, further retries or
other reports from the enclosing caller.
