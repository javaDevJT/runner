# Recording PATH additions

An empty `GITHUB_PATH` line is ignored. A whitespace-only line is retained. The legacy `add-path` command requires an enabling process or step value and nonempty data. The [command permission](../commands/README.md) and the [file destination](../command_files/README.md) together determine whether to fail, ignore the row or write a path to the global or deferred list.

The worker removes every existing entry equal under `StringComparison.CurrentCulture` and appends the supplied spelling. A later deferred flush applies the same rule to the global list in recording order. We represent the comparison by one opaque identity per equality class while retaining every byte of the observed text. Assigning those identities, decoding the file and determining when the flush runs remain caller responsibilities.

The handler reverses the resulting list and joins the spellings with a colon on Linux. An addition that contains a colon contributes that colon literally. No path normalization or trimming occurs here. The result is the prefix supplied to process and container handlers.
