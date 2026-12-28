# Proxy credentials per wrapper

Both handlers keep credentials in a local wrapper. Before its first
setter call, the proxy wrapper reads through to the wrapped object.
An explicit null setter hides a previously visible credential. Two
wrappers can therefore observe different values at the same time.

The proofs use opaque identities, including an explicit null sentinel.
The read-after-write and isolation results quantify over all identities.
The model also separates direct application to a request from the
conditional write to a proxy and the handler credential slot.

This assumes two distinct wrappers over the same underlying proxy,
no concurrent mutation of that object and completed setter calls.
No token parsing, signing or credential material enters the model.
