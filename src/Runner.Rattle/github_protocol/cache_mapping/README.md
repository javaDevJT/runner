# Access rows in a client location cache

Access rows need both a moniker and an access point. Each service
location needs a mapping name and a location. An empty string fails
those checks. The caller supplies the SDK's key comparisons, including
the service type and GUID pair. A later matching row replaces the
selected value.

The [zone selector](../access_mappings/README.md) still looks up the
default mapping even when an eligible client row exists. The
[proofs](proofs/Lib.antt) show why selecting a client cannot make up
for a missing default. URI and directory operations can fail separately.
