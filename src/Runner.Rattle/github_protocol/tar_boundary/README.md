# Linux archive boundary

The pinned action manager and both updaters run tar for a Linux tarball. The [reference extraction rule](../archives/README.md) accepts a successful action extraction with exactly one top-level directory. Extra regular files do not affect that count. The [local action reader](../../src/action_source.rt) requires exactly one top-level entry, a directory without a symbolic link, and verifies each observed target after extraction. The proof keeps those decisions separate.

The listing rules describe the Linux replacement. A verbose tar listing supplies the mode, byte count and names. Actions admit files, directories and links with no payload. The link walk preserves the archive root, allows leading parents within it and refuses a parent once a child has been named. It consumes every slash component, including trailing empty ones. A successful result is the number of retained directory components before the named suffix. The topology rule takes the host's checks for archived parents and destinations. Missing parent entries are permitted. Named destinations must be ordinary files.

The [updater](../../src/self_update.rt) admits ordinary files and directories, then checks an exact manifest. The count rule assumes verified names, kinds and uniqueness. All 16 required entries must be present. The four Alpine entries must be complete or absent. Expanded limits are 512 MiB for updates and 1 GiB for actions.

The [source ranges](sources.tsv) identify where upstream delegates extraction. Listing syntax, name decoding, filesystem identity, duplicate detection, manifest enumeration, tar execution and the final observed link destinations remain host responsibilities. No theorem here establishes filesystem containment under concurrent changes.
