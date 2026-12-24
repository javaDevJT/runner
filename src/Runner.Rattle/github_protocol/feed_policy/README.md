# Production live feed decisions

The [reference policies](../reporting/README.md) describe the Actions
fallback and close tests independently of the production code. The
contracts check the implementation on every Boolean combination and
every pair of 32-bit counter patterns. Numbered and unnumbered
[REST fallbacks](../feed_delivery/README.md) also retain separate states.

Closing needs more than five attempts and an integer percentage
greater than 50. Just over half is insufficient. With 51 failures in
101 attempts integer division gives 50. The model checks wrapped
multiplication and negative bit patterns as well as small counters.
It assumes post-increment counters at the actual send-exception site.

The two URL transforms have a deliberate difference. For an Actions
URL of `http://x?http://a`, the [source transform](../feed_url/README.md)
gives `ws://x?ws://a`. The Linux selector yields a seven-byte offset
for the leading scheme, preserving the query as `ws://x?http://a`.
The proof checks both values and their order, including embedded
strings, incomplete prefixes and case differences. Results-only jobs
leave the URL as supplied. URI validation and transport admission
remain separate checks. A chosen route says nothing about whether the
server received the lines.
