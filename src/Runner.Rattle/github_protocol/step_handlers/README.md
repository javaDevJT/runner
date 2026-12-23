# Handler updates to step telemetry

Specialized handlers can overwrite one field without changing the others. The script handler writes a nonempty shell command only for action steps. A plugin selects its main or post entry point and validates that it is nonempty. The Node handler stores the runtime selected for its host. The model reuses the [Linux runtime proof](../action_runtime/README.md), including the container hook flag and the successful Alpine probe.

The container handler labels a repository reference `Dockerfile` and other sources `DockerHub`. This decision looks at the action source even for a repository manifest that names a registry image. A composite always uses `composite`. Only the main stage sets pre/post flags on Node, container and composite actions. Only the main composite records its child count and whether any declared step is a script or a different reference type. An empty main list sets both flags to false and the count to zero.

Container hooks add a compact object as an already serialized string. The inner key is `hookScriptPath` under the default VSS property naming rule. The contract assumes the caller supplied the quoted, escaped path. That path is machine metadata, which the job telemetry masking pass does not cover. The outer serializer and error paths before an assignment are outside these update operations.
