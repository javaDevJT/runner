# Thread and stack snapshot

The debugger reports thread 1. Slot zero is frame 1, including while idle. It shows completion only when both the completed flag and the source view are present. The handler snapshots the current step, completed array, source and completion flag together. Start frame, levels and thread filters do not change the response.

History IDs are assigned from 1000 at completion and retained when a later response reverses the list. The formula covers the SDK's representable count and IDs before signed overflow. The current frame looks up its line at request time. History keeps its saved line, even if a source cannot be attached. All rows use column 1. End coordinates are unassigned and the total is present.

The [source view](../dap_layout/README.md) supplies line numbers. [Inspection](../dap_inspect/README.md) treats only the current slot as a live context. Handler scheduling and object lifetime remain host observations.
