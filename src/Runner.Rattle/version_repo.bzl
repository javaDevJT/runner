def _runner_version_impl(repository):
    version = repository.read(repository.attr.version_file).strip()
    components = version.split(".")
    if len(components) != 3 or not all([part.isdigit() for part in components]):
        fail("src/runnerversion must contain a major.minor.patch runner version")
    repository.file("BUILD.bazel", 'exports_files(["version.bzl"])\n')
    commit = repository.getenv("RUNNER_SOURCE_COMMIT") or "unknown"
    if commit != "unknown" and (len(commit) != 40 or not all([c in "0123456789abcdef" for c in commit.elems()])):
        fail("RUNNER_SOURCE_COMMIT must be a full lowercase Git commit hash")
    repository.file("version.bzl", "RUNNER_VERSION = %r\nRUNNER_COMMIT = %r\n" % (version, commit))

runner_version = repository_rule(
    implementation = _runner_version_impl,
    attrs = {"version_file": attr.label(allow_single_file = True, mandatory = True)},
)
