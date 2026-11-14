# The agent against the fixed workflow

Both call the same three tools against the same frozen snapshot, and both answers go
through the same checks, so a difference between them comes from how the tools were
called rather than from what was available.

3 requests, written before either workflow existed and recording the correct
outcome for every row.

## Results

| Workflow | Requests | Outcomes correct | Refusals preserved | Faithful | Median latency | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed | 3 | 18 / 18 | 9 / 9 | yes | < 50 ms | $0.0000 |
| Agent | 9 | 54 / 54 | 27 / 27 | NO | 10,944 ms | $0.0128 |

## Per request

| Workflow | Request | Outcomes | Refusals | Faithful |
| --- | --- | ---: | ---: | --- |
| fixed | messy-input | 5 / 5 | 1 / 1 | yes |
| agent | messy-input | 5 / 5 | 1 / 1 | yes |
| agent | messy-input | 5 / 5 | 1 / 1 | yes |
| agent | messy-input | 5 / 5 | 1 / 1 | yes |
| fixed | mixed | 8 / 8 | 3 / 3 | yes |
| agent | mixed | 8 / 8 | 3 / 3 | yes |
| agent | mixed | 8 / 8 | 3 / 3 | M-1: lists analogue 'CHEMBL4103121 (Tanimoto 0.8125)' that was never returned |
| agent | mixed | 8 / 8 | 3 / 3 | yes |
| fixed | new-series | 5 / 5 | 5 / 5 | yes |
| agent | new-series | 5 / 5 | 5 / 5 | yes |
| agent | new-series | 5 / 5 | 5 / 5 | yes |
| agent | new-series | 5 / 5 | 5 / 5 | yes |

## What the comparison says

Across 9 agent runs the science was never wrong: 54 of 54 outcomes correct and 27 of 27 refusals preserved, the same as the fixed workflow. The gate was never overridden, no potency was invented and nothing was called inactive.

The checks still rejected 1 of 9 runs, for this reason:

- lists analogue 'CHEMBL4103121 (Tanimoto 0.8125)' that was never returned

The compound is right and the similarity is right; they are written into a field typed for identifiers. It is a formatting slip rather than a fabrication, and it appeared in some runs and not others with the prompt and temperature unchanged.

The fixed workflow answers in milliseconds for nothing. The agent takes about 11 seconds and costs money, and on these requests it added nothing the tools were not already doing, because the chemistry in input handling is deterministic and lives in `validate_structures`.

**On this task the fixed workflow wins.** That outcome was written into Plan 05 before either was built. Tuning the prompt to clear the remaining check would not change it: the agent would still cost a few thousand times more for an answer the fixed workflow already gets right.

[Requests](../data/requests) · [Traces](../runs/traces) · [Plan 05](../docs/plans/plan-05-agent.html)
