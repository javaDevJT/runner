# Plugin inputs and string context access

GetRunnerContext and GetGitHubContext require the parent to be a DictionaryContextData. A CaseSensitiveDictionaryContextData has a different base type. Parent absence or a bad cast faults. Within a valid dictionary a lookup miss returns null. On a hit the return expression casts to StringContextData and the implicit conversion to string reads data.Value. A null object or another kind therefore faults. A present string object with null backing storage instead exposes the empty string. Here outer None denotes an exception, Some(None) denotes a null return.

For a non-null input dictionary and valid name, a miss and a null input have the same result. Missing and empty values violate a required input. A whitespace-only string is nonempty. String interpolation for the debug call uses the actual value or an empty string before checking the requirement. The proof models successful diagnostic delivery, independent of the subsequent return or exception. The unescaped diagnostic is sensitive. The model does not print it.

The debug flag uses the SDK conversion with the default false. It accepts 1, true and $true ignoring ASCII case without trimming. A missing or null flag is represented by an empty string. This is a plugin-local decision. Argument validation and whole-process debug settings use other paths.
