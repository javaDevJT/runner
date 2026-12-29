# Challenge header selection

The response wrapper supplies an empty enumeration when a header is absent. The credential and the handler consume three collections differently.

* A fixed access token treats any `X-TFS-FedAuthRealm` value on a 302 as a challenge. Even a single empty entry counts. A 401 suffices on its own.
* A grant credential examines every `WWW-Authenticate` value on a 302 or 401. The ASCII case-insensitive substring `Bearer` may appear anywhere in one entry. Concatenating entries could manufacture a match.
* The VSS handler checks only the first `X-VSS-AuthenticateError` value. Spaces count. The first send may still refresh the token. On a later send that error stops another token request.

The [attempt rule](../poll_failures/README.md) uses one-based sends. Both runner OAuth providers report noninteractive token acquisition. This model assumes well-formed header collections and ASCII authentication scheme spelling. The returned action describes the response before a validation, refresh or disposal callback can fail.
