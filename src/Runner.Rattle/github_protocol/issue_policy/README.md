# Worker annotation decisions

These bindings compose the worker's retention and owner selectors.
The proof equates their result for every count and flag combination
to the [reference destinations](../preparation_owner/README.md) from
the C# child creation, collection and completion paths.

Apply the count to the destination owner at the time of addition.
A replayed child consumes a slot after that owner's direct issues.
An ordinary task never depends on the job annotation switch.
When a child uses the root collector, disabling job-level annotations
leaves it without a Run Service annotation. Its timeline and log can
still contain the issue.

This projection assumes the message passes conversion, the issue
severity is recognized, and the enclosing owner actually completes.
The [ordered publication model](../issue_publication/README.md)
also covers issues that fail conversion.
