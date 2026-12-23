# Input to a launched process

A missing redirect channel closes the child's stdin as soon as the invoker reaches setup. With a channel the asynchronous writer checks the process completion task before each read and uses the separate writer cancellation token during that read. A completed read with null input skips the write. An empty string writes one LF. Each successful write uses a UTF-8 stream without a preamble, appends the Linux newline even when the payload already ends in one, and flushes. Unless the caller requests a persistent channel, the first such write also closes stdin.

The trace retains a stable identity for each non-null payload, so it can prove order and duplicates without holding any credentials. The frame contract takes the payload after UTF-8 encoding. A pending read can win the race with exit and still write because the loop has no second completion check before WriteLine. A read interrupted by the token can end without a successful line. This model assumes successful channel creation, writes and flushes. It makes no promise about partial kernel writes or reader consumption.

The default host can send a script input, including the serialized container hook request. A plugin context also uses the one-line path. Node actions and Docker exec use a null redirect channel. A container hook can launch its own process independently of the step's standard input.
