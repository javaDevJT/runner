# Worker advice for an outdated runner

This check is part of legacy job completion when updates have been
disabled. The input is the list actually returned by the service.
The model compares every numeric triple with the current version and
selects the greatest triple for display. The sorted service order is
immaterial when the greatest values are equal.

Any upgrade can trigger advice for a failed job. The other advisory
requires at least two rows with the current major and a greater minor.
The comparison counts rows. Two identical package versions qualify.
Two newer major versions alone cannot trigger that advisory.

Network and conversion failures are represented by a failed check.
The reference handler catches errors and logs them. A separate contract
covers which package endpoint, token and query the worker uses.
