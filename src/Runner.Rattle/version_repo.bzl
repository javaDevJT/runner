def _runner_version_impl(repository):
    version = repository.read(repository.attr.version_file).strip()
    components = version.split(".")
    if len(components) != 3 or not all([part.isdigit() for part in components]):
        fail("src/runnerversion must contain a major.minor.patch runner version")
    repository.file("BUILD.bazel", 'exports_files(["version.bzl"])\n')
    repository.file("version.bzl", "RUNNER_VERSION = " + repr(version) + "\n")

runner_version = repository_rule(
    implementation = _runner_version_impl,
    attrs = {"version_file": attr.label(allow_single_file = True, mandatory = True)},
)
