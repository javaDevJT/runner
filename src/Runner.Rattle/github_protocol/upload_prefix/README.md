# From a local upload to an item suffix

The [source branches](sources.tsv) take a fresh file existence observation
after the [plugin resolves its input](../artifact_path/README.md).
A file uses the length returned by `GetDirectoryName`. A directory keeps
its own length after trimming trailing Linux separators. The uploader
removes that many UTF-16 units plus one from each queued full path.

For example, given a parent of `/`, uploading `/ab` as a single file
leaves `b`. Enumerating `/` and finding the same file leaves `ab`.
The [proofs](proofs/Lib.antt) also cover an empty suffix and a cut through
a surrogate pair. The parent result, enumeration and successful file open
come from the host. These rules end at the joined units, before slash
replacement or a URI encoder processes the string.
