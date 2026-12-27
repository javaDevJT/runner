# GitHub context assembly

The worker installs a string for the system token even if its value is
empty. A nonempty system job string reserves the next slot. The server's
ordinary dictionary then overlays those rows. An absent, null or
case-sensitive `github` object fails before worker setup. Empty strings
from the server still override the system values.

The [dictionary history](../step_dictionary/README.md) uses triples of
original spelling, ordinal-ignore-case class and opaque value identity.
Class and spelling IDs 0 through 3 stand for `token`, `job`, `workspace`
and `host-workspace` in their canonical spelling. Other spellings use
distinct spelling IDs and the same class. The job option denotes a
nonempty system job. The token value always exists. No value ID has
special meaning, including zero.

A workspace update writes the optional host key first and the ordinary
key unconditionally. Turning translation off preserves an incoming
host key. Directory discovery and [path substitution](../input_paths/README.md)
are separate steps. The string projection records the bytes supplied to
Base64 for masking and the resulting context entries. The encoder and
masking effects remain external.
