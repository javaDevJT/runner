# Custom image request on disk

Once the post condition passes, the worker creates the directory and replaces `.snapshot/request.json` below the runner root, the parent of `bin`. The location contract takes that absolute directory in normal Linux spelling. SaveObject uses indented VSS JSON and an explicit UTF-8 encoding. The filesystem, serializer and byte preamble are host operations.

The [DTO fields](../nested_fields/README.md) use `imageName`, `condition` and the nullable `version`. A rejected legacy version drops the JSON field and leaves the version blank in the first output. Four output calls follow the save. Their strings are modeled before masking, line splitting and console forwarding. None of those messages acknowledges the creation of a hosted image.
