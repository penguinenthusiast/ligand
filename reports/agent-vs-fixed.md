# The agent against the fixed workflow

Both call the same three tools against the same frozen snapshot, and both answers go
through the same checks, so a difference between them comes from how the tools were
called rather than from what was available.

3 requests, written before either workflow existed and recording the correct
outcome for every row.

## Results

| Workflow | Requests | Outcomes correct | Refusals preserved | Faithful | Median latency | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed | 3 | 18 / 18 | 9 / 9 | yes | 2.3 ms | $0.0000 |
| Agent | — | — | — | — | — | — |

## Per request

| Workflow | Request | Outcomes | Refusals | Faithful |
| --- | --- | ---: | ---: | --- |
| fixed | messy-input | 5 / 5 | 1 / 1 | yes |
| fixed | mixed | 8 / 8 | 3 / 3 | yes |
| fixed | new-series | 5 / 5 | 5 / 5 | yes |

## The agent did not run

`RuntimeError: no API key. Put OPENROUTER_API_KEY in ligand/.env, which is git-ignored (Plan 05, decision D22).`

The comparison is therefore one-sided, and this report says so rather than
presenting the fixed workflow's numbers as a result. The agent needs an API key in
`ligand/.env`, which decision D22 leaves to the project owner. Everything else is
built and exercised offline by the tests, which drive the same loop with a
scripted model.

[Requests](../data/requests) · [Traces](../runs/traces) · [Plan 05](../docs/plans/plan-05-agent.html)
