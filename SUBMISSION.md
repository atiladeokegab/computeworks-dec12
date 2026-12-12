# Submission checklist: Superteam UK x ComputeWorks, Track 3 (Verifiable AI Agents)

Deadlines (UTC, 12 Dec): code freeze 16:45 · submit on Superteam Earn 17:45 · live demo 18:00 (5 min + Q&A).
Checked against the listing's submission requirements. Status as of integrate/main; update each line when it changes.

| Requirement (listing) | Status | Evidence / what is left | Owner |
|---|---|---|---|
| Public GitHub repo with README | Done | Repo is public; README links setup, demo, live box and verify command; `main` moves to green integrate/main SHAs only | Zeus |
| No keys committed | Done, checked on every push | `scripts/secret_scan.py` scans every blob in history (PEM keys, 64-byte keypair arrays (the one exception: SHA-512's IV table in tweetnacl's files), `"secretKey"` fields, `.env`, `sd_`, Anthropic/OpenAI/GitHub/AWS/Google/HF tokens); runs first in CI | Integrator |
| Works from a clone | Done | `uv sync --locked && (cd kit && npm ci)`, `uv run pytest -q`, offline demos; GitHub Actions `ci` runs them on every push | Integrator |
| Link to the verification evidence on Solana | Done | Signed live run `20261212T140608Z-paidmodel-704707` on our own validator: [SOLANA.md](docs/evidence/SOLANA.md), log in `docs/evidence/`. Two transactions on the organisers' official devnet programs (issue_tdx_challenge succeeded; the reference consumer refused): [devnet-official.md](docs/evidence/devnet-official.md) and the README section. The README's `uvx ... intentlock-chain verify` command for 704707 exits 0 (checked 15:0x UTC) | Devin2 (chain), Zeus |
| Live demo, 5 min + Q&A at 18:00 | Ready, run at 18:00 | Live box http://136.71.64.250:8080/ (village at /arena); deck `docs/deck/index.html` (also on Pages); arena, town3d and pages are merged | Zeus, build-live |
| Backup recording (recommended) | Done | [3-min demo film](https://github.com/atiladeokegab/computeworks-dec12/releases/tag/demo-film-2026-12-12) (GitHub release, asset `paidmodel-demo.mp4`), linked from the README caption; a 10 s GIF cut is on the README | Zeus, build-play |
| Headline number with run id + commit | Done | README "Results": real shop 3/3 paid, sibling and 4-bit copy 3/3 refused for 0 SOL, sneaky shop paid once then refused, all from run `20261212T140608Z-paidmodel-704707`; 64-trial measurement in `docs/DETAILS.md` | Hermes |

## Not merged into integrate/main yet
- `zeus/deploy` (the box's deploy branch); stays off main today by Zeus's ruling.
- `hermes/bench` (AgentDojo runner, separate history; its numbers are cited in `docs/DETAILS.md`).
