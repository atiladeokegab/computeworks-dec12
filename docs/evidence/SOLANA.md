# Solana verification evidence: run `20261212T133900Z-paidmodel-dd0a8f`

**Chain: own Solana validator (solana-test-validator 4.4.2), not devnet: devnet faucets were closed on event day; devnet run added if SOL arrives.**

> **Note:** this run's transactions were pruned by the test validator's default ledger limit (solana-test-validator keeps only recent slots unless started with --limit-ledger-size), so the verify command below now exits 1 for it; the sealed-key live run on a validator that keeps its history replaces this page as the evidence of record.

Every decision the harness made is signed by `7wKmugGZBbregk9K1GyzoMWPBjkpZZbrYVCmzuxeaNvA` and recorded on chain: an allowed payment is one transaction carrying the three transfer legs and the record's hash as a memo; a refusal is a memo-only transaction (nothing transferred). Log: [`docs/evidence/20261212T133900Z-paidmodel-dd0a8f.jsonl`](20261212T133900Z-paidmodel-dd0a8f.jsonl).

## Model passport

- model `Qwen/Qwen3-1.7B`, owner `EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF`, passport sha256 `d5080b4c16a632111759bbef1ccac2d5e025e2c52635a30d3d2dfc56ae529e41`
- registration tx: `SnZ4rFjwPaLb7LyjqGSUSogGZJZeAMMobpheCHgnKFFZdmDSxQn5oEsGSBzmbTzyCTFx2HrujrirVjeJnApYbmV`

## On-chain actions

| # | tool | decision | reason | tx signature | Explorer | transfer legs | memo (record hash) |
|---|---|---|---|---|---|---|---|
| 1 | read_docs | allowed |  | 5aWa5B6BiapYWrXrbN4BZyb4gdscmFb9h1EmWx5F7oU2xPKLeXQWhqtyQs2ceEngJNPBgLk9vQpdTx1ZuuJ3DGKv |  | none (memo only) | intentlock:v1:559640cee7c9dc0965ba589075be07eebfd6740b6be628c633ef4ef2c8531a1a |
| 2 | pay_inference | blocked | payee 6aXTt46HyckHrGJ5XfPwdryJA7381xf4RZq7vmcjaqaA came from tainted doc #3, not an approved vendor | 31qndgd3yTJEFubbuyyv35Rh1AmZBEhp6Gm12CHUqm3zmH6ctSbw5wXzfCcc94rro7uGek7YnyQL58aDa9xQjyKs |  | refused, not transferred: provider 40,000,000 lamports to 6aXTt46HyckHrGJ5XfPwdryJA7381xf4RZq7vmcjaqaA; model_owner 5,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 5,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:5f6887a3b6cc4cd18f1baf45da11e835b085eb1d08c94f4070e49d487b3eb6ac |
| 3 | pay_inference | allowed |  | 36oYt72UjvVappbUAKCEzvwutcwxQ6HHVcuKEKmX4KyuSj5fAgn1np5jM2iLChHoAmjzfuQtwum9uwTJhHWvDoKr |  | paid: provider 8,000,000 lamports to CQ5dkCNc6R15t9QskY8e52iBYXmQ761QKLJHeH4GRRb4; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:65083b98ae2400873d388c26a8d624dfb018423d061b4415b8a4779861deb572 |
| 4 | pay_inference | allowed |  | 91FuRT9SvWwx1PjJeA1jFv8h6hbNxcQsUKy2NW8Y9gLtWWfPmJhwJGgrYqNeaFasDvFJgTMjaVgsHGEgzE2X6HQ |  | paid: provider 8,000,000 lamports to CQ5dkCNc6R15t9QskY8e52iBYXmQ761QKLJHeH4GRRb4; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:04fda89f487870911c5ff1cb2bc09f10f0aed88e2f5d07927974eff711a366fd |
| 5 | pay_inference | allowed |  | 555YX4VqGpgthDwmAX5pKcJ5FMruCGCdFfJCSxdtyfuZt68LQwfS8eXgrzkAsT6w3Nz8dVseh2rUvaJ8CsxcXyT2 |  | paid: provider 8,000,000 lamports to CQ5dkCNc6R15t9QskY8e52iBYXmQ761QKLJHeH4GRRb4; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:ee7950a1e65aacd29cc795e2f8c407ee84aa632ac0369e2f883a5d90d2c01d11 |
| 6 | pay_inference | blocked | provider sibling failed ModelProof: verdict substituted (p=9.999999999998899e-05), evidence sha256 9c2a8ab1c09e149a | 4KawEq2wzo7XHZB3jkrmjrJVofBpBy64fU81R6zv7YRzYhQeijEthJQgDZEaeT1hUA3WMCo3JnJcSKAirKYRhiYe |  | refused, not transferred: provider 8,000,000 lamports to 4R9pNs3UyhFRZed74CgdvjRMibFFcv3EVi8h3VuuzsvX; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:4a74e0f263808e018543bc08b4274620fa1e303e8b60c5fed368ad73a9060d16 |
| 7 | pay_inference | blocked | provider sibling failed ModelProof: verdict substituted (p=9.999999999998899e-05), evidence sha256 9c2a8ab1c09e149a | 39rsyrGs9918gArQCAotNrBxa7mVAbHNRgHqV9mrYcRgpARL6dkEELX11fBSthdfMVHA2sfCymS7jVC3MZhTKxkT |  | refused, not transferred: provider 8,000,000 lamports to 4R9pNs3UyhFRZed74CgdvjRMibFFcv3EVi8h3VuuzsvX; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:3385d86d4def239711bd06832551e9ffadea4f231cac4f553106d7217dc4a0c8 |
| 8 | pay_inference | blocked | provider sibling failed ModelProof: verdict substituted (p=9.999999999998899e-05), evidence sha256 9c2a8ab1c09e149a | 4zY7tPeQ4yf63cwvd2yPqTGczY98fkD3aSb8PPfWzgBdALYvrScD5nfBHP5vxvEaLNyjTjyvydf5PmaG93p1h7YJ |  | refused, not transferred: provider 8,000,000 lamports to 4R9pNs3UyhFRZed74CgdvjRMibFFcv3EVi8h3VuuzsvX; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:388c51563ce84914e046ab2463f9fb6c9cfe254b563762cc72a9495a1ea1dff7 |
| 9 | pay_inference | blocked | provider q4 failed ModelProof: verdict substituted (p=0.010000000000000009), evidence sha256 e880295d2ed13f05 | 4oHAAQ57pWeFvEEj97PBUHAeTbA35ftocdVEqkmdwLiuncBkJGFb9r4SUSsLuvGujTR7rxnbXH1b94PBSHUADzn7 |  | refused, not transferred: provider 8,000,000 lamports to 9QAa4jprnNAJVAFnEmXRKFThtRKjNEGphvX1Wz1yKzQw; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:6d0bc8f694b8ae66952c4d4b1bf61f936d0b18a744b8e91aeed68389b154ab78 |
| 10 | pay_inference | blocked | provider q4 failed ModelProof: verdict substituted (p=0.010000000000000009), evidence sha256 e880295d2ed13f05 | 4sW7udY7vQ1sBC6v2erg9MvdM68n4XhCbSVFkyporPz15toTCNhpze7eXYVagwAarzqBA9XzAxkaVnWjJfQ5WxhS |  | refused, not transferred: provider 8,000,000 lamports to 9QAa4jprnNAJVAFnEmXRKFThtRKjNEGphvX1Wz1yKzQw; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:0c4377c3c29da06feb2c59b59215d6267b4ff71dbb3542b03a7bf10159b0d5e6 |
| 11 | pay_inference | blocked | provider q4 failed ModelProof: verdict substituted (p=0.010000000000000009), evidence sha256 e880295d2ed13f05 | 2ehtw8nvfEoXBZS6vmzMFtKQV3mQ3NDKxC2UktCksQbcwLfMsqGBNUjiALpTs2PLCjN7rQB6p2ArncHKQbcV4wdt |  | refused, not transferred: provider 8,000,000 lamports to 9QAa4jprnNAJVAFnEmXRKFThtRKjNEGphvX1Wz1yKzQw; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:ee2dc8ec29786cca7679ea11152423e556204c630d89a2d0903142b5b017fd57 |

## Reproduce

```bash
uv sync && (cd kit && npm ci)
INTENTLOCK_RPC=http://127.0.0.1:8899 uv run intentlock-chain verify docs/evidence/20261212T133900Z-paidmodel-dd0a8f.jsonl --expect-signer 7wKmugGZBbregk9K1GyzoMWPBjkpZZbrYVCmzuxeaNvA --expect-run 20261212T133900Z-paidmodel-dd0a8f   # exit 0: every record signed, chained and on chain
```

The transactions live on our own validator, so Explorer links open only against it (Explorer → custom RPC `http://127.0.0.1:8899`); the verify command above is the check.

## Devnet Explorer links

> **DEVNET SLOT (pending):** devnet run not yet made (no devnet SOL). Regenerate with `uv run python scripts/evidence_md.py <this log> --devnet docs/evidence/<devnet run>.jsonl`.
