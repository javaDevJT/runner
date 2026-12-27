# Downloading an action on Linux

[Source map](sources.tsv) · [Rattle](src/lib.rt) · [AnTT specification](specs/Lib.antt)

[Action resolution](../actions/README.md) supplies the tarball URL and a token.
The worker displays immutable package information when available. In this
upstream path it does not compare the downloaded bytes to a manifest digest.
It computes a SHA-256 for diagnostics on tar extraction failure.

## Choosing the source

A sibling `.completed` watermark short-circuits download. Otherwise, if
`ACTIONS_RUNNER_ACTION_ARCHIVE_CACHE` names an existing directory, use the
resolved repository with slashes replaced by underscores, then the resolved
SHA. With `ACTIONS_RUNNER_SYMLINK_CACHED_ACTIONS`, a successful link to the
sole nested directory in that SHA directory finishes preparation. A missing
entry or caught link error still permits trying the corresponding
`{sha}.tar.gz` file. On a miss or copy error use the network. An acquired
archive is extracted with `tar -xzf`. After a successful extraction the worker
copies the sole directory into the action destination, writes the UTC
watermark and attempts to clean up its temporary directory.

## GET and authorization

Each attempt creates a fresh file, HTTP handler and client, supplies the
runner user agents, removes any existing `X-Is-Retry` and sets its value to
`1` after the first try. The runner records the GitHub request ID if present.
It links a 20-minute timer and job cancellation to copy and flush operations.
The GET itself does not receive the linked token. The handler, HTTP client
timeout, filesystem and parsing of the absolute URL are independent inputs.

* Empty token means no Authorization header.
* Bearer requires the feature flag, an absolute URI with nonempty host and
  path-and-query, and either a `codeload.` host prefix or a `/_codeload/`
  path prefix. The prefix checks are case insensitive. They are not an
  allowlist of GitHub domains. The model uses ASCII comparisons on the
  normalized components supplied by the URI parser.
* Otherwise use Basic with the Base64 encoding of the UTF-8 bytes of
  `x-access-token:{token}`. Register that encoded value with the secret
  masker. The model proves selection and bytes before encoding.

## Response and retries

Success is HTTP 200 through 299 plus a successful stream copy and flush.
403 and 404 bypass inner retries. Access denied propagates, while a missing
action can be wrapped by the outer download handler. An operation canceled by
the job propagates. Other timeouts and failures have up to three attempts.
A final uncanceled timeout passes through TimeoutException before wrapping.
The outer filter skips wrapping on job cancellation. A wrapped download
failure contributes infrastructure category `error_download_action`.
Resolution and invalid archive wrappers use `resolve_action` and
`invalid_action_download` respectively.

The no-backoff environment switch skips waiting. Otherwise use a uniform
integer delay in [10,000, 30,000) ms, except on 429 with a usable *first*
Retry-After value. Parse either a delta or a future HTTP date. A stale
date and an invalid value have no special effect. Preserve 10 through 600
seconds exactly, including fractions from dates. A shorter delay samples
[10,000, 40,000) ms, a longer one samples [600,000, 630,000) ms. The proofs
consume parsed 100 ns ticks and characterize the delay distribution's
support. Parsing, current time and entropy remain external.
