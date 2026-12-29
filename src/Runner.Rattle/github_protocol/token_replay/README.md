# What survives a token refresh

After an eligible challenge, keep three observations separate. The provider has a cache entry, the handler has the object passed to `ApplyToken`, and the request can already carry an authorization header. Identifiers stand for token objects. The model never handles credential material.

For a fixed access token with no prompt, the default acquisition hook returns null. The provider restores the failed object in its cache. VSS carries the null result to the next send, which leaves the existing request header in place. Raw calls `GetTokenAsync` again at loop entry, where the restored cache entry can satisfy it. Both requests can carry the original value while only one handler has a token object to [validate](../token_validation/README.md) on that send.

The [proofs](proofs/Lib.antt) also cover a replacement, a competing cache update and a successful second acquisition. They condition on an eligible [retry](../challenge_step/README.md), an unchanged provider, no intervening writer during the two calls, a completed owner acquisition when the cache is empty, and no other mutation of the authorization header. They do not establish acceptance by a remote service.
