# HTTP validation order on the debugger connection

[The first four bytes](../dap_route/README.md) already selected the HTTP
path. The method helper also accepts mixed-case spelling in isolation.
It tests at least three entries from splitting on spaces **including
empty entries**. The line `GET  ` passes that part of the test. It has
no separate target or HTTP version test.

[The headers](../dap_headers/README.md) need an Upgrade token in
Connection, a websocket token in Upgrade and a key entry. Missing any
one produces 400 before the version is inspected. A valid request with
the wrong version yields 426 before a malformed key could yield 400.
A duplicate version joins with a comma and therefore fails. Duplicated
Connection fields can still satisfy the token check.

The selection proof composes the [status policy](../diagnostics/README.md)
with each header-reader outcome. ASCII method and token comparisons,
the observed dictionary, string trimming and the observed output length
of a successful decoder delimit this model. The checks leave key
decoding and the computation of the accept value to the host.
