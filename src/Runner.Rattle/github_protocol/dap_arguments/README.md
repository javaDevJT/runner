# Argument boundaries in debugger input

The splitter keeps the original UTF-16 units for each argument. It does not unescape strings yet. Inside double quotes, a backslash protects the following unit. Outside them, brace depth shields commas. Counting opening and closing braces independently preserves a negative intermediate depth. Only the balance at the end matters to this stage.

An initial comma emits an empty row. A final comma yields no additional row at EOF. If the input ends inside a string with unbalanced braces, the quote error takes precedence. A terminal backslash inside a quoted argument still leaves that quote open.

The induction covers the entire slice, including inputs longer than a managed string. To make that extension total, a brace count beyond the maximum length of a managed string has a separate result. This guard does not reject a representable C# input. The caller still has to trim a scalar argument and apply the [quoted text contract](../dap_literal/README.md). A successful split alone does not make a valid command.
