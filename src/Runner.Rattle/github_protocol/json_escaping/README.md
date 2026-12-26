# JSON escaping for expression results

Both expression engines pass keys and string values to the JSON writer.
The runner pins [Newtonsoft.Json 13.0.3](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Sdk/Sdk.csproj#L23).
The runner source check covers the calls and the classic serializer
configuration. The dependency's [escape dispatch](https://github.com/JamesNK/Newtonsoft.Json/blob/13.0.3/Src/Newtonsoft.Json/Utilities/JavaScriptUtils.cs#L153-L238)
and [scan for the first escape](https://github.com/JamesNK/Newtonsoft.Json/blob/13.0.3/Src/Newtonsoft.Json/Utilities/JavaScriptUtils.cs#L307-L335)
supply the assumptions for the encoding model. The assembly is outside the
runner source archive.

| Input unit | UTF-16 units written before the outer quotes |
| --- | --- |
| Backspace, tab, line feed, form feed, carriage return, quote or backslash | 2 |
| Other controls below U+0020, U+0085, U+2028, U+2029 | 6 |
| Any other unit, including slash | 1 |

The proof counts both units of a surrogate pair, both enclosing quotes,
and all escapes. It checks the suffix of each short escape. It assumes
the host emits the expected four hexadecimal digits on the longer form.
The sum uses the Linux x64 size bound. It does not require invalid UTF-16
to be representable in a Rattle string.
