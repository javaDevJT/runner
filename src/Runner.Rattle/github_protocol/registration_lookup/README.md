# Registration lookup and name ownership

This proof connects the logical name query to both transport descriptions. Runner Admin uses `name`, while legacy VSS uses `agentName` across all pools. The next decision needs the first returned agent even when replacement is disabled. The list projection preserves order and ignores the separate response count. The input rows here contain decoded IDs and non-null names. Query escaping is covered separately in [transport input](../transport_input/README.md).

Three spellings can differ. The requested name goes to the lookup and remains in the local settings. On replacement, the [agent body](../agent_body/README.md) retains the service row's spelling, and the [registration form](../registration_forms/README.md) receives that exact text and ID together. A successful register response supplies the saved ID. Its name is immaterial to the assignment in the configuration manager.

These obligations describe the source at the pin. The native paths have also compared names locally and used the registration response name for persistence. Any deliberate extra rejection for a mismatched service reply needs its own policy and evidence.
