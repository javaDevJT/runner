# Linux tool-cache precedence

The runner reads `RUNNER_TOOL_CACHE`, `RUNNER_TOOLSDIRECTORY`, `AGENT_TOOLSDIRECTORY` and `agent.ToolsDirectory` in that order. A missing entry advances to the next lookup. An explicitly empty entry ends the search at the default `_tool` directory under the configured work root. Whitespace is a nonempty value.

The production selector receives a byte count or absence. The loop invariant proves that a present entry remains selected for every later candidate. A separate theorem uses full strings and returns the selected path and the final lookup index. It compares that result with the pinned four-operand null coalescing expression followed by a single empty check. The value of an unused suffix cannot change either result. The suffix is represented as data, without reading any environment variables.

The default path is the result of the host's path join. A Linux worker can refuse an explicit path at validation time or reject an unsafe cache entry. Lookup precedence does not certify filesystem safety, directory creation, or the environment inherited from the service manager.
