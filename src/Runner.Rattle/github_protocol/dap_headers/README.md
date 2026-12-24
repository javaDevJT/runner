# Debugger bridge HTTP header limits

The [HTTP reader](sources.tsv) and the [debugger's TCP reader](../dap_frames/README.md)
stop on CRLF. The limit is 8,192 bytes including the CR. With 8,191
payload bytes the CR still fits. A bare LF is another byte. At EOF a
partial line returns once, followed by a null read.

The bridge tests the dictionary size **before each read**. If 63
distinct names have been stored, repetitions and a blank line still
fit. A 64th distinct name makes the next pass send a 400 before
reading that blank line. A header needs the first colon after index
zero. Trimming happens later, so a whitespace-only name can become an
empty key. Repeated keys keep the values in wire order even if one
is empty.

`parse` takes the first-colon position, results of trimming and
ordinal-ignore-case name equality through the classified events. The
fold observes the client in the absence of cancellation and I/O errors.
It normalizes the check at the top of the next iteration into the
insertion that reached the limit. `Waiting` has no inferred EOF.
