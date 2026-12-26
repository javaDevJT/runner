# Docker image setup and inline builds

The [action setup](../action_setup/README.md) determines whether a Linux pull or build step exists. For a scheduled group `passed` is the result of the setup condition and `argument` records whether the chosen key or recipe is nonempty. A build with an empty recipe can fail without issuing any Docker command.

A returned nonzero exit code permits up to two more commands, with warning waits from 1,000 through 9,999 milliseconds. A thrown command exits immediately. `prepare` reuses the [command outcome sequence](../registry_pull/README.md) without its job-container login or cleanup. The observation triple counts entered commands and delays. Randomness and elapsed time are inputs. Cache publication is a projection for one step ID in [the grouped setup](../image_groups/README.md). A successful group writes the same image to all its step IDs.

The worker assigns one fresh tag before the preparation loop. A recipe still reaching the handler uses the execution ID for an inline build and has just one command. Both paths take the parent of the recipe as build context. The working directory is the repository root during setup and the GitHub workspace for an inline build. The file check still runs with hooks, which handle the recipe without this direct command. The observer uses the terminal attempt of the shared exit-code decision to express the one-call limit.

The contracts assume successful tag formatting, path resolution and cache assignment. They do not prove Docker effects, cancellation scheduling or the identity of a loaded image.
