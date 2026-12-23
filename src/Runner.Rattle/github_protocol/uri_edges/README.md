# URI and service-path boundaries

The SDK applies two different joins. The [scanner](src/lib.rt) computes
the independent ends for both. Its [invariant](proofs/Invariants.antt)
relates each partial scan to the original input and proves that each
slice is bounded, including inputs consisting only of separators.

| Operation | Boundary behavior |
| --- | --- |
| Combine service paths | Return the other input when one is null or empty, testing the first input first. Otherwise trim both slash directions at the join. Use a forward slash if the original first path contains one, else a backslash. |
| Concatenate request URI | Trim only forward slashes at the join, insert one even at an empty boundary, then append the base query verbatim. |
| Start a query builder | Remove all leading question marks, preserving the rest of the query, including any internal question marks. |

The inputs are bytes for the observed strings. All boundary characters
are ASCII. The host provides the left part of the base URI through its
path and the original query, including its leading question mark when
present. URI parsing and normalization by the host are outside this
contract. See the [examples](proofs/Lib.antt) for mixed separators,
empty values and a doubled question mark.
