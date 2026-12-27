# Environment command outcomes

The worker receives names from two sources. A legacy `set-env` first
checks the [command permission](../commands/README.md), then requires a
nonempty name. The booleans here are the results of the two permission
lookups. A permitted process setting short-circuits the step lookup.
A [file pair](../command_files/README.md) bypasses both tests.

Both paths reject `NODE_OPTIONS` ignoring ASCII case. The worker creates
an error issue, uses the canonical spelling in its message, and puts the
submitted spelling in its internal telemetry tag. An error issue alone
does not set the command result to failed. The file loop proceeds to the
next pair. The [contracts](src/lib.rt) stop at issue construction before
masking, logging limits or server delivery.

At the reference commit the file parser accepts `=value`. A foreground
write assigns the empty key in the global dictionary before the expression
setter throws. The file processor marks the command failed and stops
this extension. A background step stores the key locally. The exception
comes later if the coordinator reaches that pair while flushing. The
[buffer proof](../environment_buffer/README.md) treats only valid pairs
as successful writes. These observations describe .NET dictionary and
context behavior. They grant no permission to create invalid host
environment entries or override [runner-owned names](../container_fields/README.md).
