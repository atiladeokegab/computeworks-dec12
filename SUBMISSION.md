# Submission checklist: Superteam UK x ComputeWorks, Track 3 (Verifiable AI Agents)

Deadlines (UTC, 12 Dec): code freeze 16:45 · submit on Superteam Earn 17:45 · live demo 18:00 (5 min + Q&A).
Checked against the listing's submission requirements. Status as of integrate/main; update each line when it changes.

| Requirement (listing) | Status | Evidence / what is left | Owner |
|---|---|---|---|
| Public GitHub repo with README | Done | Repo is public; README has one setup and one demo command, tested on a fresh clone | Zeus moves `main` to integrate/main |
| No keys committed | Done, checked on every push | `scripts/secret_scan.py` scans every blob in history (PEM keys, 64-byte keypair JSON, `.env`, `sd_`, Anthropic/OpenAI/GitHub/AWS/Google/HF tokens); runs first in CI | Integrator |
| Works from a clone | Done | `uv sync --locked && (cd kit && npm ci)`, `uv run pytest -q`, offline demos; GitHub Actions `ci` runs them on every push | Integrator |
| Link to the verification evidence on Solana | **Pending** | Needs one `--live --post` PaidModel run on the funded devnet wallet, then its Explorer links (payment tx with the decision memo, refusal memos, AttestedSignerAccount if Mode A lands) added to the README and `docs/evidence/`. The committed `docs/evidence/invoice-decisions.jsonl` is signed but not posted (`solana: null`), so `intentlock-chain verify` rightly exits 1 on it today | Devin2 (chain) |
| Live demo, 5 min + Q&A at 18:00 | Pending | Run of show agreed in the team plan; deck `docs/paidmodel.pdf`, script `docs/demo-script.md`, UI `uv run intentlock-ui`, arena (zeus/arena, not merged yet) | Zeus, Hephaestus, build-arena |
| Backup recording (recommended) | Pending | Record 16:15, frame-checked by someone who didn't cut it; link it here and in the README | Zeus |
| Headline number with run id + commit | Pending | README "Results" still says pending for the swap catch rate; the AgentDojo 38.9% to 0% replay is in (`docs/evidence/workspace-replay-summary.json`) | Hermes |

## Not merged into integrate/main yet
- `zeus/arena` (animated scene; same head as hephaestus/ui when last checked).
- `hermes/bench` (AgentDojo runner, separate history; its numbers are cited in the README).
- ModelProof `451b783` ("inconclusive" verdict) is in Hermes's local checkout but not on `github/modelproof/core`; integrate/main carries `f865a63`.
