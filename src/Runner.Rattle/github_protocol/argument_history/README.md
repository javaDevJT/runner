# What survives listener argument parsing

Each input carries its [token kind](../command_tokens/README.md) and two identities. For a key, the identities stand for the untrimmed suffix after the two dashes and its trimmed form. For a value, they stand for the exact value and the trimmed command. A help token identifies the literal help key. Equal IDs for keys denote the same ordinal case-insensitive class. Values keep their original identity. The model contains no secret text.

An accepted argument clears its key. A duplicate lookup keeps the key pending and overwrites it with its trimmed form. This makes the distinction between switching keys and reaching end of input observable. A second key inserts the preceding trimmed key as a flag. The end of input inserts the current spelling. For example, a repeated key and value can leave both the first argument and a flag.

The output preserves command order and every flag insertion attempt. The listener queries its flag set by membership, so repeated attempts cause no additional flag to be present. The proofs retain these attempts to make the cause of each flag visible. The chunk theorem allows ingestion in parts before applying the final flag operation once.
