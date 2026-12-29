# When a session error starts credential validation

Both listeners check for a specific token request exception and a federated
OAuth credential. An initial `invalid_client` ends setup immediately. Other
eligible errors trigger a single validation call at this level. A successful
reply can indicate deletion or return control to the original retry policy.
A validation exception escapes the catch.

The [broker path](../registration/README.md) first applies the migrated
settings budget and migration deferral. The [ordering examples](proofs/Lib.antt)
show that neither condition limits the legacy path. The count is observed
before the current failure. An attempted call includes provider creation,
so a constructor fault can preclude an HTTP send. SDK retries are a
separate layer.
