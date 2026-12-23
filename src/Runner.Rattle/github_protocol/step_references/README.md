# Step output references

The context stores the output value first and returns a reference for tracing. The spelling depends on the output name alone. Letters and underscore can start a property. ASCII digits can follow. The regular expression's final dollar anchor also permits one trailing LF. A carriage return, a dash and non-ASCII letters select the bracket form.

The [reference builder](src/lib.rt) inserts the step and output names verbatim. For example, an output named `image-id` on `build` yields `steps['build']['outputs']['image-id']`. This is the text returned to the caller. It need not be a valid expression for every embedded name. No reference is returned to a caller that skips a generated context.
