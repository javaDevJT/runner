# Linux installation inputs

The [pinned settings](sources.tsv) use UInt64 for an agent and Int32 for a pool. The [decimal reader](../../boundary/src/lib.rt) takes nonnegative decimal bytes. The proof establishes the full width of both accepted ranges using the production pool check. For quoted Boolean values the local JIT reader folds ASCII case and keeps whitespace. Null handling, missing values and native JSON booleans precede that branch.

The two listener decisions are kept separate. The [reference](../settings/README.md) reads `UseV2Flow` to select a listener. Successful runner-admin registration also sets this flag. The local import accepts a broker URL with either V2 or admin set and may fall back to an available legacy target if the broker URL is missing and admin is false. The [examples](proofs/Lib.antt) include inconsistent stored flags and unavailable endpoints.

The [local transport](../transport_input/README.md) admits plain HTTP only for a complete supported loopback host. The proof ties the IPv4 observation to the same host bytes. Unbracketed values use canonical decimal 127/8 or exactly `localhost` ignoring ASCII case. Bracketed values allow the short and fully expanded spellings of IPv6 loopback. The URL parser supplies the delimited host, bracket flag, scheme, port and URL observations. DNS, authority parsing and actual network access remain outside this proof.

The environment model takes a decoded Linux `.env` line. It keeps everything after the first equals sign. No separator or no name means ignore. An empty value removes an existing entry. A single space sets a literal space. The Linux C boundary rejects embedded NULs. The file reader, actual environment mutation and process launch remain host operations.
