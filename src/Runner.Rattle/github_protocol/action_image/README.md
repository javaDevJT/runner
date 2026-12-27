# Choosing an action image

[File selection](../action_files/README.md) determines the shape of the definition. A Dockerfile-only action has just an image. A loaded container manifest keeps its metadata. Either case takes the cached image for this step ID if it exists. A cache hit cannot recover a missing action file.

The helper performs Linux [path combination](../workspace_paths/README.md). Local entries start in the workspace. Downloaded entries start at the actions root, normalized repository name and ref. The optional path extends that directory. The original name's separator substitution is an identity on Linux. The action subdirectory, repository root and Docker build context can all differ.

For ASCII image conventions, a `docker://` prefix takes precedence over a Dockerfile-shaped suffix. The last slash-separated component qualifies if it begins with `Dockerfile.` or ends with `Dockerfile`, ignoring case. Matching retains the original filename spelling for file access. The upstream preparation step can reject an unrecognized image even though a local action bypasses preparation.

Directory and symlink checks, Unicode case folding outside ASCII, cache contents and the results of Docker operations are observed boundaries. A rooted path can replace its base under `Path.Combine`. This name computation confers no permission to access a path.
