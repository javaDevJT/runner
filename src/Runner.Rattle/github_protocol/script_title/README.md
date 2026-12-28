# Script group title

The title takes the first line after skipping four permitted leading
characters. It stops on either carriage return or line feed. Vertical
tab and other whitespace outside the four specified characters stay
in the title. Trailing spaces stay too.

The loop invariant relates the partially accumulated prefix and the
unread suffix to the complete title or, after a break, the fixed
result. The proof checks prefixes and termination with an arbitrary
suffix. For a decoded script, UTF-8 preserves all four ASCII separators.
The model keeps other octets opaque. The title is independent of the
normalization used for the colored body of the script.
