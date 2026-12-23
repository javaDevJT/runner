# Command settings and Linux JIT import

The [input path](sources.tsv) consumes environment keys with the
case-insensitive `ACTIONS_RUNNER_INPUT_` prefix. Matching empty values
are removed too. Only nonempty trimmed values enter the argument map.
The four secret names also enter the masker. An explicit CLI argument
wins even if it is empty. A present CLI flag wins, otherwise
[Boolean parsing](../../workflow_rules/src/lib.rt) accepts the word
`true` ignoring case. This differs from the hosted-result switch, which
uses StringUtil. Inputs to these decisions are the platform's trimmed
values. The prefix and names are ASCII. The startup type preserves
the observed enum parse, including numeric values. Without a hint a
configured service must have all three standard streams redirected
to infer Service.

[The import fold](src/lib.rt) follows the supplied dictionary's
enumeration order after base64, UTF-8 and JSON decoding. Each Linux
entry is combined with the runner root, decoded, written and marked
hidden. No Windows key protection runs on this path. An attribute
failure follows a successful write. A failed write is not counted as
completed even if the filesystem partially changed. A failed import
does not roll back earlier writes. Only a complete traversal reaches
user-agent refresh and then VSS setup. [Listener admission](../lifecycle/README.md)
distinguishes ordinary startup, successful import and failure.

A successful import of an empty map still needs valid settings and
credentials. Entry names, path resolution, decoded bytes, filesystem
effects and initialization results are observations. The pin iterates
the dictionary without a three-name constraint. The replacement
[importer](../../src/jit.rt) has a narrower accepted file set.
The model describes the pin without implementing arbitrary file writes.
