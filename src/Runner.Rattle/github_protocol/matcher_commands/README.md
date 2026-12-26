# Registering and removing problem matchers

After recognition, `add-matcher` needs a nonempty file. The owner property is irrelevant. `remove-matcher` needs exactly one nonempty owner or file. A bad combination issues a warning and returns. A string containing only spaces counts as nonempty.

On a file path, the runner first translates any container path back to the host. A relative result requires a GitHub workspace. A failed read or conversion fails the command. A null or empty collection is a no-op. Add validates the whole list, including [each definition and duplicate owner](../matcher_output/README.md), before changing the registry. Remove by file enumerates owners without validating patterns. Remove by owner bypasses the file completely.

The command handler catches exceptions, records errors and sets the command result to failed. It still consumes the recognized line. An exception from an event subscriber can follow an already committed registry change. The callback observation covers exceptions during that change. The path and load observations include filesystem access, mapping and JSON decoding. Command recognition, output echo and unrelated workflow commands have their own [contracts](../commands/README.md).
