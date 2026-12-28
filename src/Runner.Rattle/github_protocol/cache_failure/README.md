# XML cache open failures

The first attempt uses counter zero. Each retry waits for a sample
in 1 through 149 milliseconds and increments the counter before the
next open. Ten retries permit eleven main attempts. A save attempt may
also open a separate replacement stream.

The [exception policy](src/lib.rt) separates the outer open from a
failed create fallback. In particular, an XML error during an initial
read yields a null stream, an XML error during a save can lead to
recreation and a new XML error during that recreation escapes. The
[proofs](proofs/Lib.antt) include the tenth retry and both terminal
error classes.

The caller classifies exceptions and supplies the delay sample. The proof takes stream operations,
external cancellation and failed waits as observations.
