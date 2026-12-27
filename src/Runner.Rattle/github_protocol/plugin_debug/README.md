# Debug lines produced by an action plugin

Info and Verbose both delegate to Debug. The [input and variable rules](../plugin_values/README.md) decide whether ACTIONS_STEP_DEBUG is enabled. A null message emits nothing. A present empty message emits one empty debug command. Replacing CRLF with LF and splitting on LF preserves initial, adjacent and final empty entries.

The implementation carries a pending CR between bytes. An LF consumes that pending CR. Another byte first releases it and the end of input releases any remaining CR. Each resulting line crosses the [command encoder](../plugin_wire/README.md) separately. The output is the ordered sequence of complete debug strings before the console adds delimiters. The worker still applies its own command handling and masking.

The model assumes well-formed UTF-8 and successful console writes. It does not promise atomicity across several lines. The SDK locks the stream around one Output call at a time.
