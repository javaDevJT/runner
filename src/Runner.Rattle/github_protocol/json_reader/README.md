# Which JSON reader runs

The older expression entry point evaluates the argument, calls
`ConvertToString` and passes a JsonTextReader to JToken.ReadFrom. The
reader disables date coercion and uses Double for floating-point values.
There is no subsequent read in this function to demand end of input.

The newer entry point also supports an explicitly selected strict
reader. The [strict document gate](../json_units/README.md) applies
only on that path. Its successful result still requires a successful
token decode. An extra top-level token fails this check.

The exception decision starts after argument evaluation. The newer
reader takes separate paths for a JSON exception and an unexpected
failure in strict mode. Its classic branch only catches a Newtonsoft
JsonReaderException. This proof checks which wrapper runs. It makes no
claim about error text, secrets in diagnostics, or whether a reader
will accept a malformed byte stream.
