# Debugger stream probe

The bridge reads until it holds four bytes or receives a zero-byte network read. An empty or short read from the network is distinct from a partly filled application buffer. A successful read of fewer bytes than requested keeps the probe in progress. The `probe` fold states the result for an entire finite input without consuming its suffix on the wire.

Both accepted paths replay those bytes. For a replay read, `None` delegates to the underlying stream. `Some((count, next))` copies a slice of the saved bytes and advances the cursor. Even when more space is available the same read never combines the prefix with a socket read. If the buffer is empty and the prefix is pending the cursor stays put.

The model assumes successful buffer access and a consistent byte order across reads. It specifies counts and offsets. It does not execute network I/O or prove memory copies.
