# Input warnings before and after defaults

The [phase theorem](proofs/Lib.antt) relates the production selector to the [C# report decisions](../input_notices/README.md) for all names, action kinds, supplied flags, declaration and message observations, and default outcomes. Its second form uses [exact dictionary lookup](../input_warnings/README.md) for every table, including empty messages.

* The first flag means the runner emits a deprecation warning while visiting a supplied key. Lookup uses the exact spelling. Every message comes from a declaration, including declarations without a default.
* The second flag means this spelling contributes to one aggregate unknown-input warning. The runner constructs it after defaults succeed on repository actions. Declared membership ignores case. Container actions also recognize `entryPoint` and `args`.

The upstream deprecation loop is unconditional. The reference loader populates the message map from repository manifests only, so the projection assumes an empty map for the other built-in references. An exact message witnesses declaration. The production selector is called on repository inputs with a normalized name and a separate exact-message bit. The two reserved ASCII spellings are compared by ASCII case folding. This proof makes no claim about full Unicode ordinal equivalence, message sanitization, or successful delivery of a warning to GitHub.
