# HTTP client dispatch

The request-message overloads default to `ResponseContentRead`. Each
client checks for disposal and appends missing [default REST User-Agent
entries](../identity/README.md). Both enter the trace scope and pass a
completion mode and cancellation token to the HTTP client.

| Property | VSS | Raw |
| --- | --- | --- |
| Non-null caller state | Write the user-state option | Omit |
| Existing `X-VSS-E2EID` | Keep | Keep |
| Missing `X-VSS-E2EID` | Add a [D-format GUID](../headers/README.md) | Leave absent |
| Trace and completion mode | Set request options | No option writes here |
| After the send and optional test delay | Handle the response | Return to the caller |

The last component of `send` provides the optional mode used by
[response buffering](../sdk_buffer/README.md). Its first component
is the actual argument to HttpClient. The other two indicate a user
state write and a trace activity write. A supplied `true` means
headers only. The GUID generator, default products, header membership,
disposal, cancellation, dispatch, timers and stream reads are host
observations. The contracts describe decisions before and after
successful preparation. Test-only delay overflow and timer failures
are outside this model.
