# What an SDK cache open returns

The server map uses the XML helper for both reading and writing. Service
definitions use that helper for reads, then a stream without an XML
parse for writes. A read of a missing file returns no stream or document.

When the reader constructs a document and Load then throws an ordinary
XML error, the helper can dispose the stream and return null while the
output document remains assigned. The XML wrapper returns that document.
A successful create fallback clears it. The [proof](proofs/Lib.antt)
distinguishes these branches. A non-null document is no guarantee that
the contents form a usable cache.

The file and XML operations, exception classes, and the observations
of whether allocation and recreation succeeded are inputs. The model
describes the SDK and grants no filesystem access.
