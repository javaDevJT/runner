# Synthetic job source

The debugger groups a step by its action stage first, then the execution context's stage, with main as the default. It appends the scheduled steps, predicted post entries and initial post steps in that order within their sections. Null step objects are skipped.

The entry lists exclude the synthetic setup and completion. Rendering always emits all three headers. Setup occupies line 2. A blank line follows each of the first two sections. Completion occupies line 7 plus the total number of nonsynthetic entries. Even a name containing a newline contributes exactly one [quoted row](../dap_quote/README.md).

The input is the ordered, filtered list for each section. Line numbers are one-based and the index within a list is zero-based. Arithmetic describes the representable view before the host's signed line counter overflows. The returned UTF-16 content is still unmasked at this point.
