# Recognizing an incoming debugger connection

The [probe](../dap_preface/README.md) examines up to four bytes. Only the exact uppercase bytes `GET ` reach the HTTP request parser. It would accept lowercase on its own. The HTTP/2 preface, a TLS ClientHello prefix, reserved frame bits and unknown input have distinct diagnostic classifications. All four close without an HTTP reply.

A two-byte prefix can suffice at EOF. A masked frame with a supported opcode and all reserved bits clear selects a server WebSocket immediately. FIN is ignored here. This is only a stream classifier. Full frame validity and the first failed receive are decisions of the underlying WebSocket implementation.

The arithmetic extracts the low opcode nibble, the three reserved bits and the mask bit from the original bytes. Exhaustive cases for the opcode set and a postcondition on the exact HTTP entry bytes hold independently of the example prefixes.
