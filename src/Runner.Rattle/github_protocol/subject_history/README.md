# Job-wide artifact history

The worker parses an entire declaration file before looking up any name in the job dictionary. A malformed later line therefore takes precedence over an earlier potential conflict. Parsing failure preserves every previous entry and publishes none of the new rows. The model distinguishes a wrapped line error from a host exception. Each input row carries the physical one-based line number, including gaps for blank lines and comments.

Merging has a different failure rule. Each insertion becomes immediately visible to later rows and persists if another row fails. Names and digests compare ordinally. A repeated name and digest keeps the original kind. A repeated name with another digest fails, including when the dictionary already holds 500 names. A new name can fill the last slot but cannot extend a full dictionary.

The returned table preserves additions in observation order. The summary is a separate success-only output containing the positive number of additions and job total. Snapshot publication sorts by ordinal name independently of merge order.
