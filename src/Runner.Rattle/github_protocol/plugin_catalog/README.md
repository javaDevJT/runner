# Built-in plugin selection

There are four manifest keys and five assembly-qualified class names. A present `using` token takes precedence over a plugin declaration. With an absent `using`, plugin lookup folds ASCII case and an unknown key fails lookup. A missing plugin declaration has no target here. The key argument is the successfully decoded string. Full .NET Unicode case folding is outside this model.

Only checkout v1.1 has a cleanup entry. There is no pre entry. The manager checks the final class name exactly against the union of all five names, with no stage argument at that check. A different case, including a lowercased class name, fails. On success the arguments are the action verb and the exact class name. The working directory, binary file, OS argument quoting, executable provenance and CLR type loading are separate boundaries. These contracts describe the built-in .NET path at the pin. They do not assume that Linux ships or invokes the .NET host.
