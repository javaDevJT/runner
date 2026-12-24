# Selecting a Linux executable

The caller supplies observations in the order returned by file
enumeration within each [expanded PATH directory](../which_path/README.md).
The platform receives the command as its search pattern. An access
denial during that enumeration skips the remainder of the directory.
An unhandled exception ends the search. A fully qualified existing
file wins even if the search would have thrown.

For a candidate file, the source accepts a non-link. For a link it
checks both the link's parent joined to the target and the target by
itself. An accepted candidate stops enumeration. There is no execute
permission check here. Invoking the returned path can still fail.

If nothing matched, optional lookup returns null. Required lookup
throws FileNotFoundException with the command as the filename and
a fixed message suffix. The model reports that message separately
from other filesystem exceptions. It does not run any commands or
claim that a directory listing is trustworthy.
