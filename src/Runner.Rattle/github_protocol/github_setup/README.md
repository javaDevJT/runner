# GitHub context and Enterprise settings together

The worker receives an authenticated job and assembles its context in
two distinct phases. The [reserved keys](../github_seed/README.md) exist
before server assignments, which may replace their values. This order
applies even when the incoming `job` key differs only in case and the incoming
token differs from the value already registered with the masker.

The [server URL read](../enterprise_gate/README.md) follows workspace
setup. It has a separate failure outcome for an unreadable value.
Hosted runners and jobs with their own server value skip the URL writes.
For configured Enterprise runners we pass the normalized HTTP or HTTPS
scheme, the URI host and the port to the [three writes](../enterprise_urls/README.md).
The result contains the exact decimal suffix shared by the API and GraphQL
URLs, including the colon on port zero. Only scheme-specific defaults
omit that suffix.

The [production rules](../../hosted_rules/src/lib.rt) determine field
order, fallback and the presence of the port. The checks start at the
decoded dictionary and the observations from URI parsing. They do not
establish a parser equivalence for every accepted URI.
