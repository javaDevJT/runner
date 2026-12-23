# From the registration reply to saved credentials

The input contains parsed URLs and a GUID represented by two unsigned halves. Missing authorization and the all-zero GUID both prevent credential creation. The source uses `AbsoluteUri` for the endpoint string and the hyphenated `D` format for the public client identifier. Parsing, host validation and string formatting are separate assumptions. The selectors never consume a private key or token.

Runner Admin can return both a legacy and a current authorization address. A nonempty legacy address becomes primary while the current address becomes the migration candidate. Save both migration properties together only if the flag is enabled and the candidate is nonempty. The migration marker is lowercase `true`. The separate FIPS property uses `True` or `False` from the platform's Boolean formatting. Its missing-value default is the one used by [new registrations](../job_access/README.md).

The broker URL and V2 switch are independent. An empty URL property leaves the existing URL unchanged. The use-V2 property can enable the flow, and cannot clear a prior Runner Admin choice. The [settings reader](../settings/README.md) handles later file selection.
