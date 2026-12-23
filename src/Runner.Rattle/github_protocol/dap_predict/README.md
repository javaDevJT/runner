# Predicted cleanup actions

The view is built without performing an action load in the model. A row reports eligibility, load success and whether the loaded definition has a post action. The numeric ID is an equality-preserving slot for a GUID in this job.

Initial post actions seed the seen set even when their own stage or reference would disqualify a prediction. An ineligible step does not consume an identity. An eligible first occurrence always consumes it, including a load failure or definition without a post action. The last successful prediction occupies the first predicted row. No job, no action manager or an empty input yields no predictions.

Registration checks for an existing step by reference before consulting the post rows. A matching key that belongs to another step blocks all later candidates. A successful claim retains the predicted display name. Rendering then records the first entry associated with the step. The observed inputs are identity equality, ordinal key comparisons and source line numbers.
