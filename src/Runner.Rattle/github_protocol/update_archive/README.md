# Downloaded archive decisions

The release clients remove an existing candidate before the next stream
request. A failed removal advances the filename suffix inside the attempt.
Network retries reuse that suffix until another collision. File existence,
the decimal suffix and the result of testing the supplied platform prefix
are observations.

After download the reference opens the file even when the expected hash
is empty. Given a successful open, an empty expected value skips digest
validation. Otherwise the exact formatted digest string must match.
The hash function is outside this contract. A failure at this stage
leaves the download retry loop behind.

`finish` assumes a release build, a file path returned for a successful
download and no opening or hashing exception. The finally block attempts
deletion even on a mismatch or extraction failure. Copying follows a
successful extraction even when deletion failed. Debug mock files bypass
the release download and verification path.
