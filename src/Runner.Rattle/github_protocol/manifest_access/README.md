# Opening action tokens

Both reader implementations use the same [member selection](../manifest_keys/README.md) on decoded keys. Inputs open immediately and accept any token as a default. A deprecation message must be a string. The root loop holds the runs token until it has also seen any later outputs. Failure in that loop prevents conversion. Token identities in the deferred call are opaque numbers.

An ignored field and a stored default impose no new type check at this layer. Opening the runs token still requires a mapping. Container arguments and composite steps both require sequences. Only the latter trigger step conversion and an immediate check of the entire validation error list. An exception from conversion itself bypasses that check.

These decisions describe code reached after schema reading. Earlier validation can report an unknown key, a duplicate, an invalid value or an ambiguous handler. Successful conversion does not clear earlier errors. The [manifest load](../manifest_errors/README.md) still checks them.
