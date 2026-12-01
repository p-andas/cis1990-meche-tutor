# F3: where coordination helped or hurt

Agent = Orchestrator → Researcher → Explainer ⇄ Critic. Single = one LLM with kb_search, wikipedia and
python_exec, same model and format spec. Test split: agent 25/25, single 23/25 (paired bootstrap CI 0.0–20.0%,
inconclusive). All differing cases: `eval/f3_diffs_auto.md`.

## 1. Helped — test_024 (missing drag coefficient)
- Agent: pass (NEEDS_INFO true, no number). 2 LLM calls; kb_search only.
- Single: fail — assumed Cd = 0.3 and answered 324 N (it also ran python_exec on its own guess).
- Why: the agent's Explainer follows a fixed contract and the Critic checks NEEDS_INFO/ANSWER consistency; the
  single agent, free to use tools, "helpfully" filled the gap and then verified its own assumption.
- Traces: `eval/results/test/agent/traces/test_024_primary.jsonl`, `eval/results/test/single/traces/test_024_primary.jsonl`

## 2. Helped — test_022 (Carnot cycle, must use Wikipedia)
- Agent: pass — the Orchestrator's plan set `needs_external`, the Researcher fetched Wikipedia, the answer cited it.
- Single: fail — called kb_search twice, wikipedia and python_exec (5 LLM calls), then cited only the L04 notes and
  gave a worked example (62.1 %).
- Why: separating "decide what sources are needed" (plan) from "write the answer" made the source choice explicit.
- Traces: `eval/results/test/agent/traces/test_022_primary.jsonl`, `eval/results/test/single/traces/test_022_primary.jsonl`

## 3. Hurt — test_013 ("teach me how friction causes pressure losses")
- Agent: still graded pass, but status `critic_failed`: the Explainer's worked example produced an ANSWER, the
  Critic recomputed numbers the question never gave, disagreed three times and used all 3 rounds (7 LLM calls,
  4 python_exec runs).
- Single: pass in 2 LLM calls.
- Why: the Critic always runs the numeric check when ANSWER is present, even for teaching requests — the handoff
  added cost and a false "failed" status without improving the answer.
- Traces: `eval/results/test/agent/traces/test_013_primary.jsonl`, `eval/results/test/single/traces/test_013_primary.jsonl`

## Also: Critic catching a real error — test_008 (radiation)
- Agent's first draft gave the wrong value; the Critic's pint recomputation gave 1071.6 W; the revision fixed it
  (5 LLM calls). Single passed too, so this is not a pass/fail difference, but it is a direct trace of the
  coordination working: `eval/results/test/agent/traces/test_008_primary.jsonl`.
