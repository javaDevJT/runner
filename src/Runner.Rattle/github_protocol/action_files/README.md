# Choosing a repository action file

The [resolver](../actions/README.md) classifies repository references. A workspace action skips preparation. Its load path starts at the GitHub workspace. A GitHub action, including a resolved `selfRepository` alias, starts under the actions directory at its name and ref. An optional nonempty repository path selects the subdirectory in either case. The local reference here represents repository actions only. Registry and script steps use other loaders.

Both phases prefer `action.yml`, then `action.yaml`, then `Dockerfile`, then `dockerfile`. A selected manifest that fails to load stops the operation. No manifest is necessary for a Dockerfile-only action. A missing entry raises InvalidOperationException during preparation and NotSupportedException when loading. The latter assumes that resolving the path for the error message succeeds.

The original code probes `action.yml` again if either manifest probe succeeds. If the first probe succeeded but the file vanishes, the second check can direct the loader to `action.yaml` even if it was never observed. The [shipping selector](../../manifest_rules/src/lib.rt) matches the full probe sequence under stable observations. File existence excludes directories. File reads, symlink resolution, root confinement and changes between probes remain filesystem responsibilities.
