# Hosted or enterprise server

The [contract](specs/Lib.antt) starts with validated, lowercase ASCII hosts
without ports or paths. An empty slice stands for an absent URL. The
[implementation](src/lib.rt) invokes the [production classifier](../../hosted_rules/src/lib.rt)
and connects it to the [registry policy](../job_access/README.md).

1. A persisted `IsHostedServer` wins over all inference.
2. With a GitHub URL, match the three exact public names or the two
   enterprise-cloud suffixes in `UrlUtil`. `GITHUB_ACTIONS_RUNNER_FORCE_GHES`
   can force an enterprise result. A subdomain of `github.com` is not an
   exact match for that name.
3. Without a GitHub URL, `GITHUB_ACTIONS_RUNNER_FORCE_EMPTY_GITHUB_URL_IS_HOSTED`
   takes precedence over the force-GHES switch. Otherwise the primary
   server URL takes precedence over the broker URL. An explicit primary
   mismatch is final. Their allowed suffixes differ.
4. With no evidence left, default to hosted. This is important for JIT
   configuration. A hosted result still requires the registry and credential
   checks before fallback is possible.

The proof covers inference from settings and the subsequent fallback
decision. Parsing, DNS, proxy behavior and construction of the credentials
remain external. See [the source map](sources.tsv) for configuration and
registration call sites.
