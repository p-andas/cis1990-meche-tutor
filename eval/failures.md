# Failure analysis

All failures from the primary runs (test split, F1 retrieval split, F2 memory split), plus infrastructure
incidents. Generated list: `eval/failures_auto.md`; this file groups them into categories after reading the traces.
The final agent had **0 failures on the 25 test cases**; the failures below come from the comparison systems,
the feature runs and the infrastructure.

## Categories

| # | Category | Cases (system) | Cause | Fix / next step |
|---|---|---|---|---|
| 1 | **Over-strict "no assumed inputs" rule** | test_003 (baseline, agent_opt), mem_014 (memory_summary), mem_005 (memory_full) | The Explainer contract says every number must come from the problem. The model treated g = 9.81 m/s² as a missing input and answered NEEDS_INFO instead of computing ρgh. In mem_014 the summary had kept the corrected density (850 kg/m³) — memory worked, the answer rule failed. | Allow standard physical constants explicitly in the contract. |
| 2 | **Weak Wikipedia query** | test_019, test_020, test_021 (baseline; test_019 also 0/3 in repeats) | The baseline searches Wikipedia with the raw request ("teach me fatigue failure, the S-N curve…"); MediaWiki returned unrelated pages, e.g. *List of The Nature of Things episodes*, so the answer had no usable citation. The agent searches with the Orchestrator's planned query and passed all three. | Rewrite queries before external search (the agent already does). |
| 3 | **Course notes preferred over the required external source** | test_022 Carnot (baseline, single, agent_opt) | Carnot efficiency is near the L04 "efficiency and entropy" notes, so these systems cited L04; the single agent even fetched Wikipedia but did not cite it. The agent cited Wikipedia because its plan set `needs_external`. | Tell the Explainer to cite the source that actually covers the named concept. |
| 4 | **Guessed a missing input** | test_024 (single) | The car-drag question omits the drag coefficient. The single agent assumed a typical Cd = 0.3 and answered 324 N; the agent answered NEEDS_INFO. | A separate checker (the Critic's NEEDS_INFO/ANSWER consistency + the contract) is what prevents this. |
| 5 | **Critic false positive on a teaching request** | test_013 (agent: status `critic_failed`, still graded pass) | The "teach me friction losses" answer contained a worked example with an ANSWER. The Critic recomputed a number from a question that has no inputs, disagreed three times, and used all 3 rounds (7 LLM calls). | Only run the numeric check when the plan's task is `solve`. |
| 6 | **Grader brittleness (keywords)** | ret_001, ret_008 (agent, F1) | Answers were correct but phrased without the required term ("moment", "distance") — e.g. described the parallel-axis shift without the word "distance". | Use synonyms or a validated judge for open questions. |
| 7 | **Network outage not handled in the memory summariser** | memory_summary run crashed at mem_013; mem_012 saved as `error` | DNS failure (`getaddrinfo failed`). `session.compress` does not catch `LLMError`, so the eval driver crashed; the case had not been saved and was re-run after the network returned. mem_012's agent call failed inside the orchestrator and was recorded as an error (counted as a failure). | Catch `LLMError` in `compress` and fall back to full history. |
| 8 | **No total deadline on the Wikipedia call** | test_004 (agent_opt): 31,314 s wall time | One Wikipedia request lasted 31,308 s across the overnight network outage / machine sleep. `requests` timeouts apply per socket read, not to the whole call. Answer still passed. | Wrap tool calls in a total-time limit. |

## Representative cases (trace paths)

| Case | System | Category | Trace |
|---|---|---|---|
| test_003 | baseline | 1 | `eval/results/test/baseline/traces/test_003_primary.jsonl` |
| mem_014 | memory_summary | 1 | `eval/results/memory/memory_summary/traces/mem_014_primary.jsonl` |
| test_019 | baseline | 2 | `eval/results/test/baseline/traces/test_019_primary.jsonl` |
| test_022 | single | 3 | `eval/results/test/single/traces/test_022_primary.jsonl` |
| test_024 | single | 4 | `eval/results/test/single/traces/test_024_primary.jsonl` |
| test_013 | agent | 5 | `eval/results/test/agent/traces/test_013_primary.jsonl` |
| ret_008 | agent | 6 | `eval/results/retrieval/agent/traces/ret_008_primary.jsonl` |
| mem_012 | memory_summary | 7 | `eval/results/memory/memory_summary/traces/mem_012_primary.jsonl` |
| test_004 | agent_opt | 8 | `eval/results/test/agent_opt/traces/test_004_primary.jsonl` |

## Injected faults (boundary tests)
All 8 injected-fault runs (4 faults × dev + test) completed without crashing — see `eval/report.md`.
`bad_footer` and `critic_llm_fail` still passed (revision recovered the footer; answer delivered as `unverified`).
`wiki_down` and `kb_raise` completed but failed the grader, as expected when the only relevant source is removed.
