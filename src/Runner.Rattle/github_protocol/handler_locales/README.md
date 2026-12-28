# Language preferences on an SDK request

The UI culture precedes a distinct current culture. Each constructor
omits unnamed cultures. The equality input is the runtime's observed
CultureInfo comparison.

The connection factory calls Remove on a copy, deleting its first
invariant culture. The header step independently skips every empty
name in that copy. Unlike product headers, nonempty language names
are emitted in order with no duplicate test.

These contracts operate on names accepted by the runtime. They
exclude culture discovery, parsing exceptions, and header rendering.
