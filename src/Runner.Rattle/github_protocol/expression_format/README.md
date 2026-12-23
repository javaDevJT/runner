# Format validation and lazy argument order

The template expression runs first. The SDK scans it, builds literal and lazy segments, and checks every referenced index before rendering. The indices here are zero-based, relative to the expressions following the template. A parsed index fits in one unsigned byte. A malformed index or brace yields `Syntax`. An index at or beyond the number of available value expressions yields `Missing`.

The second pass resolves each referenced argument once, in order of first use. It converts that argument to a string and caches it. A nonempty specifier fails **after** the argument has been resolved, even on a cache hit. The second result lists the indices whose evaluation was attempted, including the first one that failed.

| Template and observations | Outcome | Attempted indices |
| --- | --- | --- |
| `{0} {8}`, one supplied argument that would fail | Missing index | None |
| `{0:x}`, a failing first argument | Evaluation error | 0 |
| `{0}{0:x}`, a successful first argument | Unsupported specifier | 0 once |
| `{3}{2}{3}{0}{2}`, five successful arguments | Success | 3, 2, 0 |

The input consists of parsed placeholders and their observed evaluation outcomes. Escaped braces produce literal text and no lookup. The parser, memory counter, observable string values and the effects of evaluating an argument are separate boundaries. Unused expressions must still satisfy [parser checks](../expression_limits/README.md).
