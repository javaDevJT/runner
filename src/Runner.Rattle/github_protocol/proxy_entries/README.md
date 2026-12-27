# Bypass list construction

The input consists of trimmed comma-separated fields with equality classes supplied by the platform's ordinal case-insensitive comparer. A blank field disappears before any uniqueness check. The first spelling survives. A port forms part of the equality key. Even an [ignored IPv4 literal](../proxy_octets/README.md) enters the set before exclusion.

The [two-field split](../split_pair/README.md) discards leading and intervening empty fields and keeps further colons in the second result. This is not a general URI parser. For example `::1` yields a host of `1` and no port. A nonempty field containing only colons supplies no host to the regular expression. The model returns an error for this construction failure. A filtered host drops the entry without invalidating the rest of the list.

An empty byte list means no port restriction because the split cannot produce a present empty field. URI host and port rendering, Unicode trimming and the comparer are observation boundaries. The proof assumes each field is represented by its correct equivalence class.
