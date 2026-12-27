# Preparing repository and registry actions

After [file selection](../action_files/README.md) the manifest's handler determines what the resolver needs. Node and plugin actions have no container setup. A composite returns its child steps, caching child IDs on the first visit. A Dockerfile without YAML requests a build. Local workspace actions defer this work until execution.

The [image decision](../action_image/README.md) distinguishes a recipe, a registry prefix and an unsupported repository image. A registry reference already contains the text after `docker://`. An empty registry reference fails early. A nonempty manifest value equal to `docker://` loses the prefix and leaves an empty image. With a nonempty action repository key this enters the build group with no recipe. A scheduled direct build then fails its argument check. Hooks suppress the setup step entirely. A malformed action repository key can fail before scheduling.

When the worker loads a direct registry step with hooks, it uses the declaration. Without hooks it requires a cached container for that step. This differs from the cache miss allowed on a repository definition, which can still use its own Dockerfile or manifest image.
