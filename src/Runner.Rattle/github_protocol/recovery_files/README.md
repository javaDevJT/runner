# Paged log names and duplicate pages

The paging logger writes timeline ID, record ID and page number with
underscore separators and a `.log` extension. The reader enumerates
every file in the pages directory. It removes the extension and then
drops empty segments. It does not require a literal `.log` suffix.

For each filename the model takes the Guid and Int32 parse outcomes
and record membership as observations. Page zero and signed negative
values can enter the dictionary. This collection step checks no lower
bound. When files collide on record and page the last assignment wins.
The iteration order of the filesystem is an input, so there is no claim
that the newest file wins.
