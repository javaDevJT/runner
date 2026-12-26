# Grouping Linux action setup steps

Repository image builds include the optional path before the ref suffix. This differs from [the download key](../actions/README.md), which identifies the repository and ref across subdirectories.

Each call to `group` projects one comparer class in one dictionary over the complete insertion sequence for that dictionary. The caller supplies the observed .NET ordinal case-insensitive class of a repository or image. Step IDs retain insertion order and multiplicity. Pulls retain the original dictionary key spelling. Each later build for the same key replaces the entire build record, including its working directory and recipe. Record identities in the proof stand for those values.

`slot` assumes the observed enumeration order within each dictionary. On Linux every pull precedes every build, and all setup steps are gated by `success()`. With container hooks there are no setup positions. This contract does not assume successful execution or that a setup request itself was valid.
