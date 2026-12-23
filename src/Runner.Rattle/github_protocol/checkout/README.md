# Linux GitHub repository checkout rules

This package models runner-owned decisions in `Repository/v1.0`,
`Repository/v1.1`, and `GitCliManager` for Linux x64. It does not model the
checkout action's JavaScript, execute Git, parse real URIs, encode credentials,
or sample random delays.

- `remote_source` distinguishes v1.0's supplied repository URI from v1.1's
  `https://github.com/{owner}/{repo}` URI.
- `origin_reusable` requires a Git directory, exactly one nonempty absolute
  origin URI, and equality with the expected URI.
- `checkout_ref` models pull refs as remote pull refs, branch refs as remote
  origin refs when no version is supplied, other raw refs, and version-first
  checkout for non-pull branches.
- `fetch_plan` captures the tags/no-tags command, positive depth, and
  unshallowing an already shallow repository when depth is zero.
- `fetch_retry` permits three failed-or-successful executions in total and
  returns a sampled `[1000, 10000)` ms delay only after failures one and two
  (`1 ≤ attempts_completed < 3`).
- `requirements` requires Git 2.9, and Git LFS 2.1 only when LFS is enabled.
  The Windows-only SChannel version check is outside this Linux model.
- `token_source` chooses the checkout token when nonempty and otherwise the
  GitHub context token. `credential_policy` distinguishes v1.0's request-wide
  fetch header and repository-authority LFS/submodule headers from v1.1's
  persisted GitHub authority header and its LFS authority header.
- `submodule_mode` selects none, top-level, or recursive initialization.
- `credential_cleanup` models how v1.1's post action unsets saved Git config keys,
  then rewrites `.git/config` if Git cannot unset a saved header. v1.0 has no
  corresponding post action.

Inputs such as Git command exit codes, URI parse results, token presence,
version comparisons, cancellation outcomes, and whether the config unset
succeeds are abstracted as values. The contracts specify the policy for every
such input.
