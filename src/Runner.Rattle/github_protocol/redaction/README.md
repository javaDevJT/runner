# Masking on the way to the log and the timeline

[Worker handoff](../handoff/README.md) identifies secrets, endpoint
parameters, mask hints and notifier events. [Source anchors](sources.tsv)
extend that model from registration through publication. The original
value registry and encoded-value set are distinct. An existing original
returns immediately in the sequential model. Each configured encoder
runs on the original. Registration in the reference host covers base64
and its two shifts, command-line, expression, JSON, URI and XML escaping,
double-quote trimming and two PowerShell forms. Encoder outputs and
successful matching are inputs to this model.

The reference finds literal matches ordinally. It resumes both literal
and regex searches one UTF-16 unit beyond the match **start**, allowing
overlaps. For a nonempty input it sorts all hits by start. Each `Open`
in the proved `plan` denotes one replacement marker. An `Extend` can
only enlarge or preserve the current end, even for a nested hit. A hit
starting exactly at the current end joins the same replacement. The
loop proof applies to arbitrary finite lists of observed hits. The caller
is responsible for ordering and well-formed intervals. `emit` retains
the visible gaps that surround each marker.

`accept` checks the production byte-range and point guards after UTF-8
conversion. The input is ordered and coalesced. A point needs just
one valid boundary and can occur at the end of nonempty text.
`scan` calls the production marker policy before deciding whether to
copy a character. A point after a gap emits one marker and consumes
no text. A point on the end of an existing mask joins it. The proof
in `begins` relates the two decisions for a group of hits at the same
position, summarized by its greatest endpoint. Matching, character
index conversion and complete detection of secret material remain
outside these proofs.

The issue cap is per severity. An issue can still be logged after the
tenth stored issue. Embedded issues go to their collector. Nonembedded
issues still trigger a timeline update when omitted. The issue message
is masked and limited before the optional log override. The logger
masks the tag together with the selected text. The local log, parent
log when present and queue call receive that same string. The console
queue subsequently applies its own limits.

This is a field-level contract for messages after secret installation.
It makes no assertion that arbitrary annotation data is masked or that
pre-initialization diagnostics are sanitized. The malformed-job catch
in the reference worker can write an input excerpt before the normal
secret setup. That behavior is outside the publication guarantee.
