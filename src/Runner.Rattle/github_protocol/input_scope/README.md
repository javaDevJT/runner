# Action input default scope

An input default can refer to `github`, `strategy`, `matrix`, `job` and `runner`. Its reader also registers the `hashFiles` function with one to 255 arguments. A function declaration does not add a named-value root. The pin permits no reference to `inputs`, `env` or `steps` in this schema.

The [proof](proofs/Lib.antt) separates the two namespaces, relates the production test to the [reader's declarations](../template_requirements/README.md) for every normalized name and then lifts this result to any list of syntactic roots. A separate theorem checks the [parser's argument range](../expression_limits/README.md) for every call size.

The model starts with normalized roots from the complete parsed expression and a parsed argument count. It does not prove that the native parser extracted every root, that a context is populated or that a filesystem hash operation succeeds. A loose metadata field such as `Default` can take a different reader path, covered in [input metadata](../input_fields/README.md).
