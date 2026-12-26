# Built-in artifact paths

Both pinned plugin entrypoints request the GitHub workspace before
testing whether the target is already fully qualified. The
[plugin getter](../plugin_values/README.md) can fail, return no value
or return a string. A missing value still permits a fully qualified
target. A relative target needs a non-null base for `Path.Combine`.

The [proofs](proofs/Lib.antt) distinguish a required publish path
from a download path that can fall back to the artifact name. They
use the host's qualification decision on the selected target. The
model stops before combining, normalizing or checking the file,
including the later full-path call in the publish plugin.
