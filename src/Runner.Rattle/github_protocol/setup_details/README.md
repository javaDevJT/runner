# Setup output around the repository requirement

The worker requests the source and cache lines first. A null repository
fails the assertion before any proxy or action lock notice. Empty text
still permits the debug request, both proxy notices in HTTP then HTTPS
order, and the action lock notice for nonempty dependencies. The later
directory check rejects that empty repository.

The first tuple member of `details` records whether the initial lookup
passed and which lines were requested. The second records whether that
name passes the later directory requirement. A debug request is distinct
from an emitted line. The caller supplies proxy address presence via the
resolved text and the dependency count. Neither addresses nor dependency
contents occur in the returned event list.
