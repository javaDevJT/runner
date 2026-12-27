# Background step messages

[Coordinator output](sources.tsv) supplies ordinary step log lines. The [formatter](src/lib.rt) constructs the messages before command escaping, secret masking, numbering and console admission.

Initialization clears entries, completed names and explicit cancellations before selecting the slot count. Opening a control uses each observed name lookup, retaining the ID for a miss. A known empty display name still requires a separator before the next item. Empty wait-all has a dedicated message. Empty named wait and cancel use the literal `(none)`.

A normal return prints the summary even if the selection is empty. The detail loop looks up the entries again after waiting and skips misses. It uses the observed task enum names, including `SucceededWithIssues` and `Abandoned`. An absent task result prints `Unknown`. Duplicate requests can produce duplicate lines. A propagated exception before reporting prevents both the summary and its details.

The model assumes the supplied order of the requested IDs and observations of dictionary entries and display strings. It covers each declared TaskResult and a missing result. It relies on the host for concurrent observations, undefined enum values and log transport.
