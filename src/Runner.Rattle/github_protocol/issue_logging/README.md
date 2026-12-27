# Logging an issue and changing its metadata

A known issue severity gets a log tag. When logging is enabled, a
nonempty override wins even if it contains only spaces. Otherwise a
nonempty masked message is used. Logging is independent of the record
budget and `Write` masks the selected text again. Blank annotation
filtering happens elsewhere.

An original addition writes the step number if the record has an
order and the line number only after an actual write. Replaying the
same object with logging disabled preserves the child's original line
and can replace the step number with the owner's order. The model
accepts the rendered coordinate strings as inputs.

The three results of `effects` indicate collection, record retention
and queueing a timeline update. They describe the calls made by this
method. Delivery or coalescing of the record belongs to the reporting
queue.
