# Diagnostic filenames

The original uses the job name plus `-support` under the temporary directory and a `files` child for copies. Missing build number and phase variables fall back to `UnknownBuildNumber` and `UnknownPhaseName`. Empty strings survive.

The filename formatter replaces invalid filename units in the phase. The Linux model assumes slash and NUL for the platform list. For phase `x/y` and build number `1`, the archive is `Build 1-x_y.zip`. The metadata file is `diagnostics-Build 1-x_y.json`. Its phase value remains `x/y`.

The contracts model names passed to the filesystem. The job name and build number are interpolated directly. A successful path combination or safe file placement does not follow from this spelling rule.
