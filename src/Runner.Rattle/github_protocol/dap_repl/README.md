# Debugger command selection

After a trimmed, ordinal case-insensitive comparison, only bare `help`, `help(` and `run(` select debugger commands. The last two require a closing parenthesis. Bare `run` and a space between the name and opening parenthesis fall back to expression evaluation. A recognized command with invalid arguments yields a parse error. The final contract links both outcomes to [debugger evaluation](../dap_evaluate/README.md).

The [argument scanner](../dap_arguments/README.md) produces rows. The run command checks the first as a trimmed quoted string and uses the first colon of each remaining trimmed option. The environment block finds the colon *before* trimming the pair. Whitespace preceding a colon can therefore leave an empty environment key after trimming. A second separator belongs to the value. The environment dictionary uses ordinal case-insensitive assignment when pairs are present, so a later equivalent key replaces its value.

This reference treats host trimming, prefix and suffix comparisons, casing, first-colon location, the success of parsing subsequent options and construction of dictionaries as observations. It covers error categories and dispatch. It never runs a script.
