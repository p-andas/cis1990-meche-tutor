# Failed cases — test split (primary runs)

Suspected cause is an automatic first guess; fill in **Category** after reading the trace.

| System | Case | Grader | Status | Suspected cause | Category | Trace |
|---|---|---|---|---|---|---|
| baseline | test_003 | numeric_tolerance | answered | said information was missing although the question is complete |  | `eval\results\test\baseline\traces\test_003_primary.jsonl` |
| baseline | test_019 | citation_present | answered | no citations |  | `eval\results\test\baseline\traces\test_019_primary.jsonl` |
| baseline | test_020 | citation_present | answered | no citations |  | `eval\results\test\baseline\traces\test_020_primary.jsonl` |
| baseline | test_021 | citation_present | answered | no citations |  | `eval\results\test\baseline\traces\test_021_primary.jsonl` |
| baseline | test_022 | citation_present | answered | cited the wrong source; retrieved 8 excerpts (3 from Wikipedia): citations ['meam2020_L04_efficiency_and_entropy_p1_c0', 'meam2020_L04_efficiency |  | `eval\results\test\baseline\traces\test_022_primary.jsonl` |
| single | test_022 | citation_present | answered | cited the wrong source; retrieved 10 excerpts (0 from Wikipedia): citations ['meam2020_L04_efficiency_and_entropy_p1_c0', 'meam2020_L04_efficiency |  | `eval\results\test\single\traces\test_022_primary.jsonl` |
| single | test_024 | needs_info | answered | answered instead of asking for the missing input (ANSWER=324 N) |  | `eval\results\test\single\traces\test_024_primary.jsonl` |
| agent_opt | test_003 | numeric_tolerance | passed | said information was missing although the question is complete |  | `eval\results\test\agent_opt\traces\test_003_primary.jsonl` |
| agent_opt | test_022 | citation_present | passed | cited the wrong source; retrieved 5 excerpts (0 from Wikipedia): citations ['meam2020_L04_efficiency_and_entropy_p1_c0', 'meam2020_L04_efficiency |  | `eval\results\test\agent_opt\traces\test_022_primary.jsonl` |
