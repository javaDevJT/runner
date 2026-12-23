# Diagnostic archive sequence

Setup checks the temporary directory, creates both support directories and reads runner settings. Worker selection and copying finish before the separate runner enumeration. A bad date can abort an entire selection. A missing file, copy error or existing destination can stop a copy pass after some files have been copied. The model counts successful copies. The pinned method uses the two-argument File.Copy without a replacement flag.

The ZIP is created from the entire `files` directory before the current JSON is saved. Existing staging contents may be included. There is no initial clear or extra masking pass in this method. The in-archive contract refers to an ordinary file present when packaging runs, under stable directory contents and a successful ZIP operation. Actual ZIP traversal and concurrent filesystem changes remain host observations.

An error saving metadata leaves the completed archive without a queue entry. A later error in [queue submission](../diagnostic_queue/README.md) preserves any earlier submissions. The model returns from the last queue call before the final debug output. It distinguishes successful packaging from later delivery.
