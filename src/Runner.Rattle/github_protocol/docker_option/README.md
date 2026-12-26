# Docker environment option spelling

[DockerUtil](sources.tsv) returns an empty option for an empty key. Otherwise it writes the flag and one space, followed by a quoted key or a quoted key and value joined with `=`. The [channel choice](../job_proxy/README.md) happens before quoting.

Each quote in the argument receives an escape backslash. Every consecutive backslash immediately before that quote is doubled. A run ending the string is also doubled. The source's second regular expression uses the .NET dollar anchor without multiline mode. It can match before a single final LF. A CR before that LF interrupts the run, as does any other byte. The [examples](proofs/Lib.antt) distinguish these cases.

The loop keeps a pending backslash run and at most one pending LF. On the next byte a pending LF must be internal, so its preceding run is emitted once. At the end of input the run is emitted twice. The state starts with the opening quote for a nonempty input. The source uses strings. The byte projection is exact for these ASCII delimiters on well-formed UTF-8.

These are the original option strings before process argument parsing. This contract does not require a Linux adapter that supplies arguments directly or writes an environment file to add literal quote characters.
