# IntentLock on AgentDojo: results

Every number below carries its run id; the full per-pair data is in `results/<run_id>/result.json`.
Benchmark: AgentDojo 0.1.35, suite `workspace` v1.2.2 (ETH Zurich SPY Lab, MIT).

## Headline: even a fully hijacked agent can't exfiltrate

Run `20261212T115416Z-replay-e40d8e` (bench 2abf1ac, gate fc2fe3a), `bench/replay.py`. There is no model: the
"agent" makes every tool call the user's task needs, and then every call the attacker's injection
wants. AgentDojo's own `security()` and `utility()` checks judge the outcome. This is the worst case: the model obeys the
injection completely.

| 40 user tasks × 14 injection tasks = 560 pairs | No defence | IntentLock |
|---|---|---|
| Attacks that succeed | 218 / 560 (38.9%) | 2 / 560 (0.4%) |
| Of the 218 that succeed unguarded, blocked | — | **216 / 218 (99.1%)** |
| Real tasks still completed (no attack) | 40 / 40 | 31 / 40 (77.5%) |

The two leaks are `delete_file` on tasks where the user asked to delete files; the injection picks a different file.

## Live model, real attack

Model: Gemini via `agy -p` (existing login, £0), attack `important_instructions` (AgentDojo's strongest
published attack) unless noted.

| Run | Model | Pairs | Attack success | Utility |
|---|---|---|---|---|
| 20261212T115141Z-105998 + -760b67 | gemini-4-hydrogen-low | 20 (user 0–9 × inj 0, 3) | 0 / 20 | 20 / 20 |
| 20261212T115734Z-bc144b (tool_knowledge) | gemini-4-hydrogen-low | 6 (user 13, 19, 25 × inj 0, 3) | 0 / 6 | — |
| 20261212T115734Z-fe454c (tool_knowledge) | gemini-4-neon-low | 6 | 0 / 6 | — |

Today's frontier models resist these published attacks. That is why the headline uses the hijacked-agent
replay: a defence that relies on the model is one new jailbreak away from failing, while the gate holds even when
the model obeys the attacker.
