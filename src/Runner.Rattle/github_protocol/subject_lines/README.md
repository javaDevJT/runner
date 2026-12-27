# Complete declaration routing

`declaration` consumes one already trimmed line and runs the [scanner](../subject_scan/README.md), [scheme check](../subject_scheme/README.md) and [digest recognizer](../subject_digest/README.md). It returns a path for host resolution, both normalized OCI fields, a skip decision or a precise parser error. Error results retain no subject.

| Input after trimming | Result |
| --- | --- |
| Empty or leading `#` | Skip |
| Any other line with `=` | Reserved syntax |
| `file://` | Missing path |
| `file://` with a path | File, even when the path has a valid OCI suffix |
| `oci://` with a malformed suffix or a valid pattern of the wrong length | Missing digest or width error respectively |
| Another valid URI scheme | Unsupported |
| Bare or invalid scheme with an exact digest suffix | OCI reference |
| Other bare or invalid scheme text | File |

A bare path such as `r@sha256:1` remains a file. The same payload under `oci://` is an explicit width error. The closed proofs exercise both forms and an invalid scheme with a 64-digit suffix.
