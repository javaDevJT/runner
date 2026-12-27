# VSS agent lookup, creation and replacement

Configuration searches **pool zero** for the supplied name. Its only other query entry is `includeCapabilities=False`. Both request expansion flags stay null, as do the property filters and demands. The model takes a non-null name and expresses the query before URL encoding.

The worker uses the first returned slot. An empty collection or a null first entry allows creation. A found entry requires replacement approval, including for an unattended configuration. Missing labels when defaults are disabled prevent both writes. These are the effects of one iteration. A prompt and a failed unattended iteration can both produce no write for different [reasons](../registration/README.md).

The VSS write targets the selected pool. Its PUT uses the id of the selected agent. Both POST and PUT use an entire TaskAgent. The original SDK declares the same resource and version for all three calls. The service can still [negotiate](../locations/README.md) a different supported version. GitHub's [runner administration body](../registration_forms/README.md) is a separate dictionary.
