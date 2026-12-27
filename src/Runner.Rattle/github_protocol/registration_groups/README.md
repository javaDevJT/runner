# Selecting a runner group

The server response is an ordered sequence of rows. Each row keeps the signed pool ID and an identity for the exact returned name, including a possible null. The optional comparison key represents the name's ordinal case-insensitive equivalence class. A null name has no such key. The request key denotes the result of a successful [runner group option read](../registration_defaults/README.md). Failed or incomplete prompts stop before this decision. The model treats a missing pool list as an empty selection. It assumes successful decoding of each row.

Runner Admin maps `runner_groups[].default` to the internal flag and `is_hosted` to the hosted flag. Legacy VSS supplies these flags directly. First find the first internal row, whether hosted or self-hosted. When any non-hosted row exists, use the internal name as the prompt hint and pick the first non-hosted name match. The service's ID and name survive together. Failed matching reports a missing named group, even if only one row exists.

With no non-hosted row the listener does not ask for a name. It uses the first internal pool or reports no self-hosted groups. This is a distinct path from resolving a supplied name. The proofs isolate order, spelling, null names and hosted defaults. The native registration paths need separate caller checks for this behavior.
