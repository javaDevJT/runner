# Overlapping Docker action directories

The runner replaces each command key with its generated host path before the hook sees it. The CLI also generates the paths it puts on its option list. The [membership theorem](proofs/Lib.antt) shows why two directories suffice here. All seven keys produce slash descendants of the command directory for any invocation. The [five-directory priority](../action_mounts/README.md) leaves only the workspace above that directory.

If the workspace is `/t` and temp is `/t`, the path `/t/_runner_file_commands/4.output` projects to `/github/workspace/_runner_file_commands/4.output`. With a disjoint workspace it projects to `/github/file_commands/4.output`. The hook uses the result in the environment dictionary. The CLI uses the same path after the key and equals sign. The option function applies only to runner-generated command files. Ordinary values never pass through it.

The command filename convention describes the local implementation. The [reference generator](../action_delivery/README.md) uses a GUID suffix instead. The local home and workspace values are fixed even if the host roots overlap. These contracts assume successful mount preparation and distinguish the command path from access to the file itself.
