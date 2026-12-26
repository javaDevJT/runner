# Composite setup and cleanup

The runner distinguishes a prepared post step from an action that reached registration.

1. After recursive preparation, a remote repository action with a pre handler becomes a job pre step at the top level and a cloned pre step in the parent's ordered list when nested. A nested remote cleanup is pushed only when declared. A nested local action gets a provisional cleanup clone even before its definition is known.
2. The main stage of a local composite prepares and reloads its definition. The action runner warns about unsupported local pre handlers. Pre and main may register a cleanup before evaluating inputs. A failure later in either stage cannot undo that earlier registration.
3. Root actions register on the job stack. Embedded actions reserve their actual condition by ID. The first registration wins within each collection. Job extension cleanup bypasses the action ID check.
4. The composite post stage enumerates the candidate stack in reverse order, omits IDs that never registered and uses each registered condition. For push order `A,B,C` and registrations `A=p,A=q,C=r`, the result is `C=r,A=p`.

The [model](src/lib.rt) uses equality-preserving IDs for actions and conditions. Its history contains executed embedded registration requests, including repeats. It assumes the input list already represents the preparer's push order. The two local flags deliberately describe different source comparisons. Action preparation uses exact alias equality. Runtime dispatch ignores case.
