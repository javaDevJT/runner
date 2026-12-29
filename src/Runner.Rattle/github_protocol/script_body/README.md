# Script body writes

The group title and the colored body use different newline rules.
The body normalizes CRLF once, trims final LF characters, splits on
LF and wraps every string in the cyan bold and reset escape sequences.
A bare CR survives even at the end. All-empty content requests one
colored blank line. Leading and interior blank rows are preserved.

The state holds one possible CR. At a break it consumes that CR if
present. A second CR releases the first as data. The stored row count
advances through a nonempty segment and leaves any following blanks
pending. The caller selects only that prefix using `printed`. The
[debug writer](../command_debug/README.md) shares the pending-CR rule
and retains all trailing segments.

Only decoded script bytes are modeled here. The calls go through the
execution context's masking, log and console path. These functions
do not write any log data.
