# Shipping workspace policy

The Linux selector must return the [reference cleanup mode](../workspace_cleanup/README.md) for every input, including mixed-case ASCII keywords and unknown strings with spaces. The equivalence theorem connects the production equal-length and indexed comparison to the source model's normalized comparison. The model assumes the runner's ASCII option vocabulary.

For `outputs`, the original constructs a list from the pipeline's immediate directories. It removes the first equal full path for each tracked repository. The membership proof covers an arbitrary list of tracked paths for a single directory. A direct directory occurs once in a normal listing. A nested checkout has a different path from its parent. Preserving the former does not automatically preserve the latter. Files do not participate. Other modes can still reset directories through their own paths.

## Additional Linux constraints

A job may have written the tracking file. The replacement checks each relative segment before using a saved path. It rejects a changed pipeline root, no child, empty segments, single and double dots, slash and NUL. A backslash is not the Linux separator. The checks assume splitting preserves empty entries. The production caller separately validates owner and repository names and reserves runner directories.

The reference enumerates the pipeline even if its configured workspace is missing. The replacement prevalidates the checkout directory before the outputs sweep. A missing checkout can therefore prevent deletion. This deliberate restriction and the segment checks are separate from the reference policy. File handles, directory races, symlinks, permissions and actual removal stay outside these proofs.
