# Production refresh selection

[The proof](src/lib.rt) applies both production `wire_rules` selectors
to the same decoded responses as the [VSS method proof](../vss_reader/README.md).
The named equivalence obligation covers all statuses, body sizes, media
types, decode outcomes and string values. The SDK has a branch for
missing content headers. For that branch the adapter returns no change
before invoking the production body selector. For a response with a
content header collection, an unknown size differs from zero.

The service call returning an HTTP error takes precedence over an absent
body. For a JSON entity an unsuccessful decode or a null wrapper reaches
the report path. A missing, null or empty `Value` in a real wrapper means
no change. A nonempty string reaches base64 decoding. The host supplies
the decoded envelope and string, with field-name resolution performed
before this boundary. The models do not assert equivalence of JSON coercion,
base64 decoding, UTF-8 handling or filesystem writes.

The [last gate](../updates/README.md) can admit at most one save. Selecting
credentials still requires the existing OAuth and identity checks. Selecting
settings still requires matching agent ID and name.
