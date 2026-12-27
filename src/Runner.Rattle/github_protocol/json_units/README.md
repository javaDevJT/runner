# JSON escapes and depth

The [Linux reader](../../src/json.rt) is used for inbound records and by [fromJSON](../../src/expressions.rt). The pinned runner passes job messages to a configured JSON deserializer. It uses a separate parser for the optional strict [expression reader](sources.tsv). These paths have different evidence.

* The [four-digit theorem](proofs/Lib.antt) relates the Linux hexadecimal computation to the separately specified [service error header](../service_error/README.md) calculation on every four-digit input, including invalid digits. This equivalence ends at a UTF-16 code unit. A header may carry a lone surrogate.
* A Linux JSON escape consumes the next escape only to complete a high surrogate, and rejects a lone low surrogate. The caller has observed the escape prefixes and collected the bytes. The proof stops before UTF-8 encoding and host error reporting. It does not assign malformed-input behavior to Newtonsoft.Json.
* The strict expression reader permits 100 nested containers. The local parser permits 128. The depth input counts enclosing containers, excluding the candidate value. At the limit an ordinary value can still be read. The token count in the strict gate counts complete top-level values. The library leaves lexical validity, JSON token production and the configured reader selection to separate observations.

The classic fromJSON path uses JsonTextReader. The strict settings belong to the optional newer reader. They do not establish job-message parser limits.
