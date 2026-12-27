# File commands and summary publication

[The file manager](sources.tsv) gives each step seven files. It replaces
the previous suffix with a fresh GUID, creates each file, offers its
extension an initialization hook and puts the resulting host or translated
container path in the corresponding GitHub context entry. A failed
initialization hook only warns. The table proved by `names` covers the
registered extensions including the two [artifact declaration commands](../subject_files/README.md).

Linux env, output and state files consume LF only. A CR before LF stays
in the field. Path files instead use text-reader lines. Nonempty path
lines remove prior equal entries before appending to the applicable
prepend list. `line` is a byte-offset contract for the production LF
scanner on UTF-8. It specifies the first LF and the absence of an earlier
one. The caller distinguishes EOF at entry from a final unterminated line.

`header` receives the first offsets of the two separators. The first
one wins. The simple form in this revision tests the whole, already
nonempty line. A leading equals sign therefore yields an empty key.
Heredocs require both name and delimiter. Body lines compare ordinally,
including a retained CR. Except for the delimiter, each must end in LF.
The value excludes the last LF before the delimiter and preserves
internal ones. The iterator yields each completed pair immediately.
`destination` selects the target before any subsequent setter validation.

`outcome` connects the production file-error merge to the proved
[step results](../job_outcomes/README.md). It accepts an unhandled
extension error in an otherwise processed step. The manager catches
that error, marks the command failed and continues with the remaining
files. The caller distinguishes this failure from an extension that
adds an issue and returns.

The proof calls the production `command_rules::step_summary_action`
with the original byte count. A nonempty file of exactly 1 MiB is
eligible. Oversize records an error issue. Scrub each returned
line before adding a single Linux LF. The resulting file has a separate
[Results size check](../uploads/README.md). After successful scrubbing,
`transfers` names the attachment and selects the possible HTTP calls.
The root record owns the timeline attachment. An embedded step uses its
own ID for the name and Results record. Queueing the attachment precedes
the optional Results call even when Results-only mode will suppress the
attachment transfer. Neither call requests source deletion. The Results
request is first and final with zero log lines.

These contracts assume the stated filesystem, decoding, masking and
queue observations. An exception during the summary try block records
an issue. They do not establish atomicity across the two queues.
