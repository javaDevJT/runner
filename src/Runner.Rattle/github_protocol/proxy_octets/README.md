# IPv4 addresses in the bypass list

The pinned runner ignores a bypass entry whose host matches its IPv4 regular expression, including an entry with a port. It requires four decimal components, each between zero and 255 without leading zeroes. The policy does not ask a platform IP parser to recognize abbreviated, hexadecimal or other forms.

The state remembers how many dots have been seen and which digits can continue the current octet. A single zero closes an octet. After `25` only digits zero through five can continue it. A single LF can follow a complete address because the .NET end anchor matches before the last LF. This matters when a port follows the host inside an already trimmed entry.

An unmatched literal is simply eligible for later host matching. URI loopback detection in the router is independent of this list filter.
