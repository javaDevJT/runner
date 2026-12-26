# Workflow reference and setup continuation

The three observations are the presence of a workflow path, the
presence of the workflow SHA and the length of its optional ref. An
empty path is present. An absent SHA suppresses the suffix altogether,
while an empty supplied SHA still yields the at sign and, for a
nonempty ref, empty parentheses.

The worker writes this line before the [inputs assertion](../setup_groups/README.md).
The outer boolean records that write. A missing continuation means
setup failed at the assertion. Otherwise the result selects the input
group and then the complete job name. The name can appear even for a
job without a workflow file path.

Values are pre-mask interpolation text. The caller supplies the
variable dictionary lookups and the .NET whitespace test.
