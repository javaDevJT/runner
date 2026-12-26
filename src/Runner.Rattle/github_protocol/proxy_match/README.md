# Routing a request by host and port

A bypass entry of `*:80` also matches port 443. The source checks the literal wildcard before testing ports. Named entries use the URI's rendered port including the default, so a restriction of `0443` differs from `443`.

The expression `api.test` matches the apex and `one.api.test`, but excludes `badapi.test`. A leading dot excludes the apex. The suffix comparison uses the existing [ASCII comparator](../route_keys/README.md). This proof assumes ASCII host comparisons, or input keys with equivalent ordinal case normalization. The caller supplies the runtime's URI host and port spelling. It does not infer ports or apply DNS normalization.

The [constructor](../proxy_entries/README.md) processes the entire bypass list first. A malformed later field can therefore prevent a request despite an earlier wildcard. A successful lookup short-circuits on its first match.
