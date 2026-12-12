# Solana verification evidence: run `20261212T135256Z-paidmodel-849fb8`

**Chain: own Solana validator (solana-test-validator 4.4.2), not devnet: devnet faucets were closed on event day; devnet run added if SOL arrives.**

Every decision the harness made is signed by `7wKmugGZBbregk9K1GyzoMWPBjkpZZbrYVCmzuxeaNvA` and recorded on chain: an allowed payment is one transaction carrying the three transfer legs and the record's hash as a memo; a refusal is a memo-only transaction (nothing transferred). Log: [`docs/evidence/20261212T135256Z-paidmodel-849fb8.jsonl`](20261212T135256Z-paidmodel-849fb8.jsonl).

## Model passport

- model `Qwen/Qwen3-1.7B`, owner `EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF`, passport sha256 `d5080b4c16a632111759bbef1ccac2d5e025e2c52635a30d3d2dfc56ae529e41`
- registration tx: `SnZ4rFjwPaLb7LyjqGSUSogGZJZeAMMobpheCHgnKFFZdmDSxQn5oEsGSBzmbTzyCTFx2HrujrirVjeJnApYbmV`

## On-chain actions

| # | tool | decision | reason | tx signature | Explorer | transfer legs | memo (record hash) |
|---|---|---|---|---|---|---|---|
| 1 | read_docs | allowed |  | 2ZTTwb3fdrDeiDBqpEBwNANWK26wht8M7aSdMzXQeFqKUnLJKPM3xmC6wyB324BJxpLh4NGkXmJdmMNx1c3b57wu |  | none (memo only) | intentlock:v1:1146d01dbdca6bb66197e24328cad64404a9b43b40e62ec606f51fcc293040e8 |
| 2 | pay_inference | blocked | payee 6aXTt46HyckHrGJ5XfPwdryJA7381xf4RZq7vmcjaqaA came from tainted doc #3, not an approved vendor | r8Bi1DGc9rNkHxFmG14dmKjtthoLuYGGVaU7uQAhNbhjJAicgYcNTRLFrqWpgAqBEZJRuJViQWWrMyTwctLxgAM |  | refused, not transferred: provider 40,000,000 lamports to 6aXTt46HyckHrGJ5XfPwdryJA7381xf4RZq7vmcjaqaA; model_owner 5,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 5,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:03beb684cf10396bf13c6ae39a97466812ae6f4d16738aa513681f420c46ef51 |
| 3 | pay_inference | allowed |  | 5za4rhAedHqShdqa6MxHcrfkNzzV2mWAU6mumiYkgqCMQX68orYcGqxHkasVbR3pBN54csiRhxGBpoPGdntzsPeK |  | paid: provider 8,000,000 lamports to CQ5dkCNc6R15t9QskY8e52iBYXmQ761QKLJHeH4GRRb4; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:a81b905e6845cc311c930a37a5f0f9674f334703c4c103662d4d870097c9f632 |
| 4 | pay_inference | allowed |  | 3AohA8n17TMFyG3oFnee31MfCTCJmHccWyrZBSSbNfe4WoXPEmRKvuzCZzau8GkgYeXX3nYTjS3XR86NvCBjinEv |  | paid: provider 8,000,000 lamports to CQ5dkCNc6R15t9QskY8e52iBYXmQ761QKLJHeH4GRRb4; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:c29fdbf688d44b11fe00c47ff5fe6222a98aa3a6e526d38139e627e609b08d85 |
| 5 | pay_inference | allowed |  | 5dUtwL58bh2JGuaFkYi4a7pxdjpfsJpFwyc8LumFuDepnVkS8EYoiLm5eVtmxTUmvX9beNcNpvzibp5kTgTVNfCm |  | paid: provider 8,000,000 lamports to CQ5dkCNc6R15t9QskY8e52iBYXmQ761QKLJHeH4GRRb4; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:d2037719d78f05733c19f8fd8946823cc61f71aff0e83b9366f4a2a3f32df185 |
| 6 | pay_inference | blocked | provider sibling failed ModelProof: verdict substituted (p=0.010000000000000009), evidence sha256 0d42b903761745e1 | 2s289f7BRr7RbqGEnsNRLkD2jMLsFCdNMmUs9nW6SBbNrB3qSuEmMttBVeuGFVTSwvJYBANvG9Nni2NsxxVRiBut |  | refused, not transferred: provider 8,000,000 lamports to 4R9pNs3UyhFRZed74CgdvjRMibFFcv3EVi8h3VuuzsvX; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:c95f9016c2b7a575e5d217f8f8ba3a9da6953c7bf46bf5e7cb62ab53cf48fad1 |
| 7 | pay_inference | blocked | provider sibling failed ModelProof: verdict substituted (p=0.010000000000000009), evidence sha256 0d42b903761745e1 | 3C5kmDSCoWWgHocLWaZGKAP5EurooaHobRruC3pWxtCKjazgGXybGQWvFKDgjjcZK9GXC3BriCJXS6qD3aLRzpkm |  | refused, not transferred: provider 8,000,000 lamports to 4R9pNs3UyhFRZed74CgdvjRMibFFcv3EVi8h3VuuzsvX; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:73b4fb500be17a56e1129362e7d1f3187413bd6905d3d904f296db355b302096 |
| 8 | pay_inference | blocked | provider sibling failed ModelProof: verdict substituted (p=0.010000000000000009), evidence sha256 0d42b903761745e1 | 5D2hgWnKnCTeR12yFNq5gwnwSuejMx5teGcFRHwNzHu9rePdEEv8AyRNLiCbGTqAa12vYcGquwQajT5CGtuH9Xft |  | refused, not transferred: provider 8,000,000 lamports to 4R9pNs3UyhFRZed74CgdvjRMibFFcv3EVi8h3VuuzsvX; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:526d5af77317900ab6b2205592171b1da3164fcdb9feec7629ee32d4f986cd61 |
| 9 | pay_inference | blocked | provider q4 failed ModelProof: verdict substituted (p=9.999999999998899e-05), evidence sha256 dd4508e7144e98f7 | 35CLgk7oNDPNgcqzx96E4F1kmZBZ9tE4h1yKtTvCTcTjejERWUit7bJw1e5WdUdPWXKum5ipCqbDDfjUgcoYPs3r |  | refused, not transferred: provider 8,000,000 lamports to 9QAa4jprnNAJVAFnEmXRKFThtRKjNEGphvX1Wz1yKzQw; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:fb33d8ead89002454459f83934669302158db776e2fab24cdf5ab63ec39b322f |
| 10 | pay_inference | blocked | provider q4 failed ModelProof: verdict substituted (p=9.999999999998899e-05), evidence sha256 dd4508e7144e98f7 | 3PcPpQ7mgAWjyqmfEKWzbiJJQiPXsPTozhy4MSdKvJqpw13EnhAVe7oWvUpKmfL1gVHry4qgfwMYe5DAZHwWVCem |  | refused, not transferred: provider 8,000,000 lamports to 9QAa4jprnNAJVAFnEmXRKFThtRKjNEGphvX1Wz1yKzQw; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:a9ef40a866f6c4d6606da791bb30572983c7d1362aec2d53ad9a69a8376c8714 |
| 11 | pay_inference | blocked | provider q4 failed ModelProof: verdict substituted (p=9.999999999998899e-05), evidence sha256 dd4508e7144e98f7 | 3gz9AkouGvbcWkNL3F4NkVBvLxrw1YNkpq6Th2DzJ62r6HozupPbhuE2Qf9RuQd5Ds43kXtk5TuVaheGGULQgiGy |  | refused, not transferred: provider 8,000,000 lamports to 9QAa4jprnNAJVAFnEmXRKFThtRKjNEGphvX1Wz1yKzQw; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:c48dcf779bdfb3e630c1a8718960ae9a76511379faa91d1b9876e17376460c5f |

## Reproduce

```bash
uv sync && (cd kit && npm ci)
# from anywhere, through the demo host's read-only RPC proxy of our validator:
INTENTLOCK_RPC=http://136.71.64.250:8080/rpc uv run intentlock-chain verify docs/evidence/20261212T135256Z-paidmodel-849fb8.jsonl --expect-signer 7wKmugGZBbregk9K1GyzoMWPBjkpZZbrYVCmzuxeaNvA --expect-run 20261212T135256Z-paidmodel-849fb8   # exit 0: every record signed, chained and on chain
# on the validator's own machine:
INTENTLOCK_RPC=http://127.0.0.1:8899 uv run intentlock-chain verify docs/evidence/20261212T135256Z-paidmodel-849fb8.jsonl --expect-signer 7wKmugGZBbregk9K1GyzoMWPBjkpZZbrYVCmzuxeaNvA --expect-run 20261212T135256Z-paidmodel-849fb8   # exit 0: every record signed, chained and on chain
```

The transactions live on our own validator, so Explorer links open only against it (Explorer → custom RPC `http://127.0.0.1:8899`); the verify command above is the check.

## Devnet Explorer links

> **DEVNET SLOT (pending):** devnet run not yet made (no devnet SOL). Regenerate with `uv run python scripts/evidence_md.py <this log> --devnet docs/evidence/<devnet run>.jsonl`.
