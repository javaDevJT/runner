# Results returned to GitHub

The production step policies are checked against the C# outcome and
conclusion split and then composed with the [task serializer](../encoding/README.md).
The input status is an ordinary normalized process code. The separate
canceled and skipped flags denote the branch taken by the worker. Canceled
takes precedence for inconsistent synthetic inputs. A failed step allowed
to continue still has a failed outcome. The serialized task succeeded.

`worker` covers ordinary success and failure, cancellation, and a missing
report. Missing report is the Linux supervisor's equivalent of observing
an invalid worker return code. C# also distinguishes abandoned work,
skipped results and results with issues. Its numeric return codes and
service-specific crash paths have separate [completion contracts](../completion/README.md).
This model makes no claim that all abnormal process exits or crash reports
are observed equally by the supervisors.

The publication functions compare an already evaluated string with the
observed output of the masker. The proof does not reason about discovering
secrets. The old URL argument represents an upstream string token only. C#
can retain it when a new evaluated URL is rejected. A worker that always
drops the URL on rejection has a stricter policy in that case. Never infer
that a retained token is safe to expose. Evaluation exceptions, unlike
masking decisions, fail finalization and merge failure into the job result.
