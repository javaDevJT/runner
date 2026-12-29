# Client service definitions

The service type, identifier and display name must be nonempty. An
identifier is a GUID conversion, with no additional nonzero check.
The relative path element must exist. A case-insensitive dictionary
maps Context, WebApplication and FullyQualified to 0, 2 and 3.
An empty path becomes null only for FullyQualified.

For the three version strings, an absent or empty value means no
version. An invalid nonempty value can throw. The [proof cases](proofs/Lib.antt)
cover these distinctions. The XML loader, GUID and Version parsers
and conversion to lowercase are external. The selector accepts only the
normalized attribute words used by the SDK.
