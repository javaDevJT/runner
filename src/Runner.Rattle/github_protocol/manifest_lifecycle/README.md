# Action hooks after conversion

A JavaScript action keeps the original version token and script spelling in the loaded object. The [handler selection](../action_runtime/README.md) forces Node 24 when the handler is created. The version theorem relates the two values while rejecting missing main text and tags outside the supported set.

| Property | JavaScript | Docker |
| --- | --- | --- |
| Startup hook | `pre` | `pre-entrypoint` |
| Cleanup hook | `post` | `post-entrypoint` |
| Conditions | `pre-if`, `post-if` | `pre-if`, `post-if` |

The converter defaults a missing condition to `always()` and retains a supplied string. The loaded action advertises a hook only for a nonempty path. Empty strings are useful observations at the converter boundary. The [schema check](../manifest_schema/README.md) rejects them for these hook and condition fields. The linked [preparation walk](../embedded_load/README.md) uses these decisions for ordinary repositories and handles a local composite separately.

A loaded composite starts with empty pre and post collections. Each cache can supply a collection independently. The separate object built by the optional parser comparison assigns just the child steps and outputs. Its two omitted collections are null, and the comparison never queries their counts. This distinction prevents treating comparison data as a runnable object.

Plugin resolution consumes the loader's record and two optional type names. Its success requires a nonempty primary type. Only a nonempty cleanup type supplies a post handler. The model does not perform reflection, resolve paths or execute an action.
