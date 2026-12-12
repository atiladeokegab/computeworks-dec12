# Detection power: how many questions catch a swapped model

Source for every number: measure run `20261212T131351Z-measure-791bdd` (code `451b783`, results committed in
`runs/20261212T131351Z-measure-791bdd/`), derived by `modelproof/research.py` into `research.json` in the same folder.
No new model runs. Claimed model Qwen/Qwen3-1.7B; all endpoints ran on one shared x86_64 CPU host (fp32, 2 threads).

![detection chart](research-detection.png)

## 1. Per-probe mismatch rate, and probes needed for p < 0.01

| Provider | Serves | Probes that mismatch the fingerprint | 97.5% lower bound | Hidden probes for p < 0.01 |
|---|---|---|---|---|
| honest | Qwen3-1.7B | 0/64 | — | — (0 false refusals) |
| sibling | Qwen3-0.6B | 64/64 | 0.944 | 2 |
| q4 | Qwen3-1.7B, 4-bit RTN, groups of 128 | 64/64 | 0.944 | 2 |

The test assumes an honest provider on other hardware may flip a greedy token on up to 1% of probes. One mismatch
then gives p = 0.01 (not below 0.01), and two give p = 1e-4. Verify defaults to 4 probes for margin.
The lower bound is the one-sided 97.5% Clopper-Pearson bound for 64 of 64 (0.025^(1/64)).

## 2. Chance a sneaky shop is never caught

A shop serves the substitute on every paid call. Each call is spot-checked with probability q, and a check catches it
with probability c. Escape after n calls = (1 - q*c)^n. Conservatively, c = 0.944 (the lower bound, not the measured 1.0).

| q \ calls | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.1 | 0.906 | 0.820 | 0.743 | 0.673 | 0.609 | 0.552 | 0.499 | 0.452 | 0.410 | 0.371 |
| 0.25 | 0.764 | 0.584 | 0.446 | 0.341 | 0.260 | 0.199 | 0.152 | 0.116 | 0.089 | 0.068 |
| 0.5 | 0.528 | 0.279 | 0.147 | 0.078 | 0.041 | 0.022 | 0.011 | 0.006 | 0.003 | 0.002 |
| 1.0 | 0.056 | 0.003 | 2e-4 | 1e-5 | <1e-6 | <1e-6 | <1e-6 | <1e-6 | <1e-6 | <1e-6 |
| probation (first 2 calls at q = 1, then q = 0.25) | 0.056 | 0.003 | 0.0024 | 0.0018 | 0.0014 | 0.0011 | 0.0008 | 0.0006 | 0.0005 | 0.0004 |

With the measured c = 1.0, every q = 1.0 and probation entry is 0 and the q rows become (1 - q)^n.
Probation buys most of q = 1.0's protection on the first calls at a quarter of its long-run checking cost.

## 3. Cost per check

- Tokens: one probe prompt (a short user question) plus at most 24 output tokens. Mean reference answer 21.9 tokens.
- Time on the shared CPU host, per call (measure run wall time / 64): honest 11.2 s, sibling 5.0 s, q4 23.5 s. q4 ran
  while other jobs shared the host, so its figure is an upper bound, not the cost of 4-bit inference.
- A check is the same shape as one ~22-token user call, so on any provider it costs one short call. At q = 0.25,
  hidden checks add about 25% to call volume.

## Limits

- Same host for the reference and every provider: cross-hardware honest drift is not measured. The 1% flip allowance
  is an assumption, not a measurement.
- Two substitutes only. A closer fake (8-bit, fp16) may share more tokens and needs logprob evidence or more probes.
- Today's probes are public in the repo. Private pools are supported from `10af918` (`fingerprint --probes`).
