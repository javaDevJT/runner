# URI schemes in declarations

The [declaration scanner](../subject_scan/README.md) supplies the first colon. Two literal slashes must immediately follow it. Case-insensitive `file` and `oci` identify explicit payloads. A different well-formed scheme fails. Any invalid scheme leaves **the entire line** available to bare OCI recognition and to the file fallback.

The production `record_rules::artifact_scheme` predicate is used directly. The `all_prefixes` theorem proves agreement with the independent initial-letter and continuation grammar for every prefix, including empty input. The closed examples exercise scheme case, the third slash of an absolute file path, an unsupported scheme, an underscore, and delimiters after an earlier colon.
