# File-container PUT payloads

The [model](src/lib.rt) connects the [range proof](../artifacts/src/lib.rt)
to the actual bytes selected for one HTTP body. It assumes a complete,
stable and seekable input stream. The host supplies the result of a
successful gzip call and a negotiated API version. The proof never
assumes a particular gzip implementation.

1. Reject a nonpositive container ID. A zero-length file sends a single
   bare PUT. Otherwise, a negotiated
   version of at least 1.0 revision 2 permits compression. Use the
   compressed stream only if it is shorter. The client stages up to
   65,535 source bytes in memory and larger files on disk.
2. The plugin uses 8 MiB chunks, no content ID and an all-zero scope GUID.
   The SDK caps the requested chunk size at 24 MiB. The total in
   `Content-Range` comes from the selected stream. A compressed body adds
   `x-tfs-filelength` with the original file length.
3. The first and last positions are inclusive. Copy exactly that slice,
   including a short final chunk. `part` proves that the copied byte count
   matches the length in the header.
4. Before a retry the SDK waits 5,000 through 9,999 milliseconds with a
   cancellation token, then rewinds to the start of that same substream.
   The [replay theorem](proofs/Lib.antt) proves that each of the three
   attempts, when made, selects the same bytes for every stream, chunk
   size and index. The first attempt reads without a rewind.

The lower-level overload takes an explicit compression flag and optional
content ID. For nonnegative chunk sizes it checks ID validity, the 2 MiB
content-ID alignment after capping, gzip support and actual size
improvement in that order. Its validation result describes these checks
before starting the parser. A zero chunk size cannot produce a range.

For example, with a five-byte source compressed to three bytes and a
two-byte chunk size, the last PUT carries just the third compressed byte.
Its range is `bytes 2-2/3`, its content length is one and the original
file length header is five.

The obligations cover construction after a successful read. Network
delivery, changes to the file between opens, compression failures and
stream failures are separate observations.
