# Seeding a token provider

The VSS credentials object holds a provider. That provider also has a current token. These are separate cache entries. The initial lookup uses any existing provider. After a challenge, a provider that recognizes the response can be reused. Otherwise a matching federated credential can create a replacement. A null factory result leaves the provider unavailable.

The factory checks a supplied response first. An initial token avoids reading storage even if the storage location is unset. Without one, a configured store requires a nonnull location. A retrieved token becomes the credential's initial token. A nonnull provider gets the location, then the token only if it is distinct from the failed object. The proof reuses [reference-based invalidation](../oauth/README.md) for that last comparison.

`Create` designates a factory call. `publish` receives its nullability and the token after any retrieval. The predicates take the observed credential matches, callback results and object identities. They do not model prompt exchanges or a specific persistent store.
