# Worker format selectors

The proof calls the three [production decisions](../../syntax_rules/src/lib.rt). It checks that adding decimal digits never admits an index above 255, and that the worker and the [independent parser model](../expression_format/README.md) give the same classification to a parsed reference. The count excludes the format string. This distinguishes the byte range from the smaller set of usable slots after [arity checking](../expression_limits/README.md).

The result builder charges every nonempty string as 26 bytes plus two bytes per UTF-16 unit. The worker's evaluation options supply 10 MiB. The separate standalone SDK default of 1 MiB is outside this worker contract. A single fragment of 5,242,867 units exactly fills an empty counter. Two nonempty fragments with the same combined width cost another 26 bytes. A repeated value avoids another expression evaluation but costs the same number of bytes each time it is appended.

During scanning, an in-range reference is deferred. Rendering forces a fresh lookup only on a cache miss. A failed lookup precedes an unsupported specifier. Cached values still require a supported specifier. These decisions assume a parsed segment and measured widths. They do not evaluate an expression or allocate a string.
