# Execution view quoting

The debugger writes the display name on a single YAML line. Null or empty step names become `step`. Whitespace alone is retained. A quote and a backslash are escaped. Carriage return, line feed and tab have short escapes. Other [control units](../dap_source/README.md) use four lowercase hexadecimal digits after the escape prefix. Every other UTF-16 unit is copied, including surrogate halves.

These decisions apply to the worker's in-memory string before masking and JSON transport. The conversion of that string into bytes stays with the host. The `literal` helper widens each byte of the ASCII syntax fragments used by the builder.
