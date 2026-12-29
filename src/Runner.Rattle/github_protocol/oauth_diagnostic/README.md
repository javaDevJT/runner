# Which OAuth error reaches a listener

The [normal provider](../oauth/README.md) takes a nonempty access token
before looking at the error code. The separate validation call returns
the error field alone. A reply containing both can indicate a successful
issue on the first path and a deleted client on the second.

The [cases](proofs/Lib.antt) distinguish a null response from an absent
error property. Protocol error names are ASCII. The deletion comparison
ignores case, while the legacy retry exemption for `server_error` compares
exactly. Neither path trims the code. Time validity, decoding, transport
exceptions and the underlying credential implementation remain inputs.
