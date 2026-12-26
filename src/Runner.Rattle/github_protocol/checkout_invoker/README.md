# Git execution and retries

The manager looks up `git` and `git-lfs` on the process search path.
It uses the runner workspace as the working directory for the version
probes. Finding `git-lfs` triggers `git lfs version` through the Git
executable. Only nonempty
stdout counts. The version regex selects the first numeric pair with
an optional third component, and .NET parses the observed match.
Failure to determine the Git version aborts loading. A missing LFS
version blocks checkout only when LFS is requested.

The manager requires Git 2.0 and recommends 2.9. Both providers impose
their own 2.9 minimum and the conditional 2.1 LFS gate. The cleanup
task constructs a separate manager. Inputs include the results of
version comparisons and file detection. Exceptions are distinct from
ordinary nonzero command exits.

The retry loop covers both Git fetch forms and both LFS transfers. Its
process invocation receives the caller token, but its random delay
does not. The [retry bounds](../checkout/README.md) express a half-open
millisecond interval. This model neither advances a clock nor forces a
cancelled invocation to complete.
