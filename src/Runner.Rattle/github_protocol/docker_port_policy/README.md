# Linux port declaration policy

The [induction](proofs/Lib.antt) relates the native policy to the [reference port dictionary](../docker_bindings/README.md) for arbitrary lists. It checks membership against all preceding accepted values. A repeated string preserves its original position even after intervening entries. Different casing remains distinct.

The native adapter rejects empty strings and strings containing NUL, LF or CR. This local restriction applies before publishing a prefix. On admitted declarations, both the raw hook list and the ordered direct Docker `-p` fragments agree with the source projection. The proof makes no claim that Docker accepts every single-line declaration or that any port has been assigned.
