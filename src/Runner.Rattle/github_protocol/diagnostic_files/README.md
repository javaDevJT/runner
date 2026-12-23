# Diagnostic log selection

Worker and listener files use separate directory enumerations. Their filenames supply a 15-character timestamp after `Worker_` or `Runner_`. The job clock retains its fractional part. Worker logs qualify from 30 seconds before the job starts, inclusively. Runner logs qualify from the start itself plus at most one earlier path, appended last. The nearest earlier timestamp wins. A tie keeps the first enumerated file and DateTime.MinValue never beats the initial sentinel.

A matching name with fewer than 15 remaining UTF-16 units aborts either pass at Substring. A malformed full-width date aborts worker selection. Runner selection ignores it. There is no extension filter. Selection finishes before that pass copies files.

The proof consumes arbitrary finite directory observations. Each row holds a path identity, the host prefix match, the available suffix width and the parsed timestamp if valid. DateTime arithmetic uses 100 ns ticks. Culture-sensitive prefix testing, invariant calendar parsing, file enumeration and copying remain host operations.
