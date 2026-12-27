# Stored identity and first session

The [store](sources.tsv) makes a distinction between existence and a
successful read. Having only a migrated file satisfies an existence
check. An absent primary file then prevents the primary load. The
settings reader requires a non-null primary object. Only later, after
work directory validation, does a failed lookup of migrated settings
allow the existing primary configuration to proceed.

[Credentials](src/lib.rt) follow another path. The provider reads the
primary file, then loads any migrated file. An error in this second read
propagates. A decoded null may be replaced by a migrated OAuth record.
An exact `OAuth` scheme selects that file, independent of the session's
choice of settings. Provider lookup itself accepts `OAuth` and
`OAuthAccessToken` ignoring case. A credential data key is also
case-insensitive. Only the original OAuth record can turn on migration
at startup via the presence of `EnableAuthMigrationByDefault`.

The [address policy](../oauth/README.md) picks the audience before
checking for an explicit endpoint. The validation decision needs a
client ID, an audience, and the observed result of constructing an
absolute endpoint URI. Signing, access-token parsing and I/O stay
outside the model.

The [session result](../lifecycle/README.md) and the listener that
would poll are linked. A broker receives its settings in the constructor.
The legacy listener loads primary settings from the store. A successful
alternate attempt can therefore change the controller's active settings
without changing the legacy listener's file. A failed attempt on a
hosted alternate broker never authorizes retrying the primary.
The session observations start after a successful primary settings
load. They include creation outcomes, not the mechanics of connecting.
