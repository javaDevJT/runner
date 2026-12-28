# Where a detail write goes

The source masks the complete message with its optional tag before
entering either log write. Ordinary detail output passes a null tag.
The [shared payload](../redaction/README.md) represents the masked
string including any control sequences. `write` returns that value,
the optional parent copy, the local end line and the optional live
queue entry. `units` is the UTF-16 length of the same masked string.

The [line counter](../log_pages/README.md) advances for the write and
for every embedded LF. A live line carries the starting position and
the originating record ID. Earlier writes remain even if the
[queue](../queue_admission/README.md) drops a line. The total is the
counter observed under the local logger lock. The model excludes
counter wraparound.

The attempt flags assume masking succeeded and writes execute in source
order. Their result distinguishes a skipped parent from a parent failure.
Queue admission, eventual delivery and the correctness of the masking
implementation are distinct obligations.
