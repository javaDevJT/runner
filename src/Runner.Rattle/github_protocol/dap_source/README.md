# Debugger source request

The single synthesized source uses reference 1. Its name is `execution.yml`. The path replaces each control, slash and backslash in the job segment with an underscore. A blank job ID falls back to `job`. The debugger masks the name and path independently. A missing masker or null masking result preserves the original nonempty string.

The nested source reference takes priority even when it is zero or unknown. An invalid argument conversion or absent reference fails before the worker checks whether a snapshot exists. An unavailable snapshot then takes priority over an unknown ID. Each failure sends a specific message and no body. The successful body contains the masked snapshot text and omits the MIME type. The [serializer contract](../dap_fields/README.md) controls the field names.

The inputs include whitespace classification, conversion success, signed integer formatting and masking results. The source exists only within the debugger. No file is opened by this handler.
