# Composite display names

`SanitizeDisplayName` runs on UTF-16 units after the attempt to evaluate
the display name. Null and empty interpolate as an empty property. Only
space, tab, CR and LF are ignored at the front. A line break after the
first retained unit ends the field. Trailing spaces survive.

The scan bounds the display at 1,000 units, even when that leaves only
the first half of a surrogate pair. The counter excludes the later
percent escapes and the full marker ID. Encoding a split pair for log
transport is a separate operation.
