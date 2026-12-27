# Built-in shell formats and extensions

The dictionaries contain cmd, pwsh, powershell, bash, sh and python.
Both compare the complete key ignoring case. This model covers ASCII
spellings. An absolute path ending in a built-in name, a custom name
and python3 have no implicit format or file suffix at the pin.

A nonempty, left-trimmed argument tail overrides the built-in format.
The command token still selects the generated file extension. For an
implicit Linux shell, pass sh as the parsed command. For a hook, the
four exact names in the source bypass normal parsing. Only lowercase
bash in that special branch uses the sh format.

The return value preserves the exact format string before placeholder
validation, path resolution and formatting. The supplied parsed token
and left-trimmed tail are the [shell parser](../script_parse/README.md)
outputs for the same raw option.
