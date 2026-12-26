# Live feed URL

The Actions server transforms the value of `Data.FeedStreamUrl` before
constructing its URI. Two ordinal replacements run in sequence.

| Input | Actions feed | Results-only feed |
| --- | --- | --- |
| `https://x` | `wss://x` | `https://x` |
| `HTTP://x` | `HTTP://x` | `HTTP://x` |
| `https://x?http://a` | `wss://x?ws://a` | `https://x?http://a` |

The fold covers all bytes, including the query. A mismatch releases
the pending prefix and checks whether that same byte starts a new
match. There is no other possible overlap because the first letter
occurs only once in each needle. Both scheme literals use ASCII, so
on valid UTF-8 each match corresponds to the same ordinal match in
the original text. The Results server sends the unmodified value to
URI construction.

This decision starts after the caller selects a nonempty feed. Passing
a string to URI construction does not guarantee acceptance, successful
connection or permission to send a credential. The host retains those
separate checks.
