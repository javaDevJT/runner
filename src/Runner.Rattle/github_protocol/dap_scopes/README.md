# Debugger scope references

The worker tries ten names in a fixed order. Missing or null context entries leave holes. The reference for `secrets` is always 6, with a `registers` presentation hint. Both dictionary types expose named counts, including zero. Neither arrays nor scalars expose counts in the scope response. All returned scopes are inexpensive.

The variable provider requires expression values even for a cached reference. Slots 1 through 100 are reserved for scopes, including 90 unused values. The dynamic dictionary handles every other integer. For a dynamic reference the caller supplies the host's ordinal, case-insensitive `StartsWith("secrets")` observation on the stored path. The check does not require a delimiter after the prefix. A lookup hit in either branch means non-null data.

The [response fields](../dap_fields/README.md) describe null omission. These decisions select the rows before JSON serialization.
