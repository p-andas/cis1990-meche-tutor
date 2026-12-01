# Agent vs single-agent: cases with different outcomes

| Case | Agent | Single | Agent steps / LLM calls | Single steps / LLM calls | Agent trace | Single trace |
|---|---|---|---|---|---|---|
| test_022 | pass | fail | 4 / 2 | 5 / 5 | `eval\results\test\agent\traces\test_022_primary.jsonl` | `eval\results\test\single\traces\test_022_primary.jsonl` |
| test_024 | pass | fail | 4 / 2 | 3 / 3 | `eval\results\test\agent\traces\test_024_primary.jsonl` | `eval\results\test\single\traces\test_024_primary.jsonl` |
