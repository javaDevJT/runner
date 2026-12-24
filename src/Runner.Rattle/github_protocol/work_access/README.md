# Before the setup step

The original worker starts its queue and root record before preparing the work directory. It creates the directory, validates the path, then requests the first filesystem entry in it and in each parent. An empty directory is readable. An enumeration exception is an error even when creating the work directory succeeded.

The traversal has a separate limit. Missing, empty or invalid `AGENT_TEST_VALIDATE_EXECUTE_PERMISSIONS_FAILSAFE` defaults to 100 checks. A parsed value of zero or less runs no checks and fails validation. Reaching the filesystem root on the last permitted iteration succeeds. An exception beyond the visited prefix cannot displace the iteration-limit error.

The proof uses a finite chain length, including the work directory, and the index of the first failed read if any. It assumes a stable parent chain and completed Int32 parsing. A zero count stands for a missing directory before enumeration. Failures at this point enter the [work-directory completion path](../publication/README.md) before a setup child exists. Actual filesystem permissions and the native Linux workspace checks are separate.
