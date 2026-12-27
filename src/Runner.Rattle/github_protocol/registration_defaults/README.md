# Defaults for Linux configuration

The [option reader](../registration_arguments/README.md) models a validated prompt. Some callers read directly and never ask for input. A personal access token uses that path unless the caller explicitly requires one. A URL with suppression enabled bypasses validation only if it is missing or empty. Labels are optional even when the runner name is required.

The group hint is the name of the first internal group returned by the service. The name hint is the machine name. A null hint enables the built-in fallback. An empty but present hint stays empty. This matters when unattended setup lacks an explicit runner name or group. The authentication hint is the caller's default credential scheme. An absent hint there is represented by an empty default.

Both name readers accept any nonempty option unchanged. Their terminal observations contain trimmed text and the result of the nonempty validator. Work folder resolution uses the fixed directory name before any later path handling. This package does not perform configuration writes.
