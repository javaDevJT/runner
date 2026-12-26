# Action manifest rejection

[Handler selection](../action_runtime/README.md) distinguishes a missing token from an unsupported value and validates the selected handler. Both C# converters use identical strings here. Only a missing `using` without a plugin passes a plain message to `NotSupportedException`. An unsupported value passes a parameter name to `ArgumentOutOfRangeException`. Missing image, script or steps passes a parameter name to `ArgumentNullException`. The unsupported-value string omits composite even though a composite with present steps is accepted.

The conversion theorem consumes the selected failure and the original spelling and display path. It preserves the constructor argument. Exception rendering, stack traces and localization are host observations. The final load decision checks collected errors before checking the execution field. The caller reports the collected messages in order and throws a new `ArgumentException` on failure.

This is a reference for the two converters. It assumes schema validation reached the named branch and the path calculation succeeded. The local manifest parser has its own rejection text, limits and plugin support. The contract grants no permission to copy unmasked exception data into job logs.
