# Anonymous pipe word layout

On Linux x64 the SDK writes a four-byte little-endian machine integer
for the tag and another for the encoded length. The model accepts each
32-bit pattern, including those representing negative signed values.
The length predicate checks the sign before using the
[listener limit](../handoff/README.md).

The two packing laws cover all words and all in-range byte lanes.
They use native little-endian order as a platform assumption. Pipe
integrity and the behavior of BitConverter are external to this proof.
The implementation used for the native runner can transport jobs
differently.
