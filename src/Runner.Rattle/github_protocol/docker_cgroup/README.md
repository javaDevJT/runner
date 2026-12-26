# Linux container detection

The direct Docker provider reads `/proc/1/cgroup` before probing the engine. An open or read error fails initialization. In the sequence of observed rows, `None` models such an error. Line terminators are absent. A successful empty file is different from a failed read.

The shipping policy tests the prefix after a colon in an already ASCII-lowercased row. For every byte list, the proof equates visiting all colons and testing the suffix to finding the complete marker `:/docker/` anywhere in the [original row search](../container_setup/README.md). A marker split across two rows does not count. A partial marker never hides a later match in the same row.

Reading the real file and supplying decoded rows are caller obligations. The comparison follows the Linux worker for ASCII markers. Other namespaces and container technologies are outside this particular check. The container-hook route bypasses the check.
