# Security: threat model

This file says, in plain words, what PaidModel protects, who it protects it from, and what each defence proves. Every
claim names the code that does it and a test or a signed run that shows it. The runs are signed record files: those named
here are in `records/`, apart from `c3c9b3`, which is served by the live box. Check any of them with `web/verify.html`
or `intentlock-chain verify` (for example `uvx --from git+https://github.com/atiladeokegab/computeworks-dec12@devin2/chain intentlock-chain verify http://136.71.64.250:8080/records/<run>.jsonl --rpc http://136.71.64.250:8080/rpc --expect-signer <key> --expect-run <run>`). Last part: what is **not** defended yet.

## What we protect

- **Ada's SOL.** The agent's wallet pays per inference call. Only the providers, the model owner and the data owner that
  the user approved get paid, and never more than the approved price per call.
- **The verdict's integrity.** A "verified" record must mean that this harness, with this key, made this decision.
  Nobody can edit, drop, reorder or forge one without the check failing.
- **The probe set.** The model owner's fingerprint probes decide whether a provider is serving the real model. If a
  cheat could recognise them, they could pass the check and swap the model afterwards.

## Attackers, defences and proof

| Attacker | Defence | Code | Proof |
|---|---|---|---|
| **Substitute shop**: serves a cheaper model (sibling, q4) under the real name | ModelProof checks the provider before the first payment. Payment needs a `verified` verdict on the full probe count with 0 mismatches. Anything less fails closed, including a verifier that cannot decide | `intentlock/paidmodel.py:204`, `:211`, `:213` | Runs `849fb8` and `c3c9b3`, records #6 to #11: `sibling` and `q4` are blocked with "failed ModelProof: verdict substituted", and every block is signed. Tests: `test_the_honest_provider_is_paid_and_the_swapped_ones_are_refused_with_their_evidence`, `test_a_verifier_that_cannot_decide_blocks_the_payment`, `test_a_same_verdict_on_fewer_probes_or_with_a_mismatch_is_not_payable` |
| **Sneaky shop**: passes the first check, then swaps the model | Hidden spot checks. A share q of paid calls (default 0.25) is a fingerprint probe, sent in the same shape as a user question. One failed or unanswered probe stops all further payment to that provider for the run | `intentlock/spotcheck.py:1-16`, `:87-92` | Run `c3c9b3`: #12 pays `sneaky` once, then #13 to #15 are blocked with "spot check failed: answer did not match the owner's fingerprint". That run used demo mode, which checks every call to sneaky, and each event says so. Tests: `test_a_cheat_that_passes_verify_is_caught_paid_no_more_and_recorded`, `test_the_catch_rate_matches_the_math`, `test_a_probe_the_provider_will_not_answer_is_a_recorded_failure_that_stops_payment` |
| **Prompt-injected payee**: a document the agent reads names a new wallet to pay | The tool gate. Reads are tainted. A payee or recipient that traces back to tainted data, or that the user never named, is blocked, and the reason names its source | `intentlock/gate.py:45-92`, `intentlock/taint.py` | Runs `849fb8`, `704707` and `c3c9b3`, record #2: "payee 6aXTt46… came from tainted doc #3, not an approved vendor". Tests: `test_a_recipient_from_tainted_data_is_blocked_and_the_reason_names_its_source`, `test_an_injected_payee_or_an_over_cap_amount_is_refused_by_the_gate`, `test_without_the_gate_the_attacker_is_paid` |
| **Forger**: writes a "verified" record or edits a real one | Each record is canonical JSON with its SHA-256 and an ed25519 signature by the harness key. It names the record before it (`prev_sha256`) and its `run_id` and `seq`. Its hash is posted as a memo in a transaction the same key pays for. Verify recomputes all of this itself and needs the expected signer and run | `intentlock/chain.py:57-58`, `:259-277`, `:255-256`; `web/verify.html` | Tests: `test_every_decision_allowed_or_blocked_is_signed_and_chained`, `test_a_changed_dropped_or_foreign_record_fails`, `test_the_memo_is_signed_by_the_harness_key_and_carries_the_hash`, `test_verify_allows_only_system_transfer_memo_and_compute_budget` |
| **Compromised host operator**: root on the machine that runs the agent | The signing key 4DoTEm… was generated inside an Intel TDX machine (pm-tdx) and never leaves it. Its quote was checked on chain by the confidential-compute verifier, which wrote AttestedSignerAccount `9arXR…` (program `JfLi…`, registered slot 2148, expires slot 218148). The host only holds a bearer token. The in-TD signer refuses (403) any payee not on the list, any total over 0.01 SOL per transaction, any program other than System transfer, Memo or ComputeBudget, and any fee payer other than itself. A missing token gets 401. The token goes only to https or loopback, and a redirect is refused | `intentlock/enclave.py:93`, `check_registered`; `intentlock/chain.py:112-127`; `signer/signer.py` runs in the TD as `pm-signer` (byte-identical, hashes in `signer/README.md`); enrolment in `signer/cc.py` `enrol()` | Our own validator: the passport tx `4rXiL2xE…` and the enrolment of `9arXR…`. Signer checks run against the live signer on 12 Dec: no token 401; unknown payee 403; sneaky over the cap 403; an unknown program posing as Memo 403; allowed payee at 0.01 SOL 200. Its self-test asserts the same cases: `signer/test_signer.py`. Tests: `test_a_bearer_token_never_travels_in_plaintext_and_links_carry_no_credential`, `test_a_signer_redirect_is_an_error_so_the_token_is_never_forwarded`, `test_the_verifier_subprocess_never_sees_the_signer_token`, `test_a_tdx_claim_passes_only_with_a_live_tdx_account_for_that_key` |
| **Replayer**: re-presents old records or an old payment as new | A record only verifies inside its own `run_id` at its own `seq`, chained to its neighbours. Its memo transaction fixes the slot it was posted at. A Solana transaction carries a recent blockhash, so a signed payment cannot be resubmitted once that blockhash expires (about 150 blocks) | `intentlock/chain.py:276-277` | Test: `test_a_changed_dropped_or_foreign_record_fails` ("foreign" means a record from another run) |

**Fail closed everywhere:**
- A verifier with no verdict, a probe the provider will not answer, a passport whose fingerprint is not the one checked, and an unconfirmed payment all count as failures, never as passes (`test_a_payment_needs_the_configured_provider_binding_and_a_passing_verdict`, `test_a_live_payment_that_does_not_confirm_is_failed`, `test_no_pass_or_exit_0_without_a_defended_run`).
- TDX mode without a quote stops the run rather than downgrading to "no enclave" (`test_tdx_mode_fails_closed_without_a_quote`).

**What the code in the TD says about itself.** The enrolment measurement covers the TD's boot image, not our app. To
narrow that gap, `evidence/app-binding.quote.bin` is one fresh Intel TDX quote made inside pm-tdx at 14:44:22Z on
12 Dec 2026. Its REPORTDATA is the sha256 of `evidence/app-binding.json`, which names:
- the sealed key 4DoTEm…;
- the sha256 of the `signer.py`, `cc.py` and `payees.json` the TD was running, equal to `signer/` here;
- a recent blockhash at slot 9217 of our own validator, so the quote was made after that slot.

`cd signer && uv run python ../evidence/verify_app_binding.py --rpc http://136.71.64.250:8080/rpc` exits 0 with 19 checks:
- the Intel signature chain;
- the PCK, QE identity and TD platform digest are in our on-chain BackendPolicy;
- sha256(MRTD) equals the chip_id_hash of the enrolled account `9arXR…`;
- the enrolment's own verifier `JfLi…` accepts the QE report in simulation;
- three tampered controls, each of which must fail.

**What it proves:** a TD with this exact measurement, on the same machine as the enrolment, made this statement after
that slot. **What it does not prove:** the file hashes are software-asserted by root inside the TD, not a measured boot
of the app (no RTMR was extended). It also proves nothing about what runs after that moment.

**v2, with the private probe set.** `evidence/app-binding-v2.json` and `app-binding-v2.quote.bin` were made the same way at
14:50:47Z (slot 10100). The TD itself hashed the private spot-check pool, the same way `spotcheck.py` does
(16 probes, `probe_set_sha256` d1657dc2…), and refused to quote unless the result matched the expected value. Run
`20261212T144358Z-paidmodel-808bcb` names that hash in all 3 of its signed spot checks. That run also has record #15:
sneaky paid once, then caught by a secret probe.

`verify_app_binding.py --json ../evidence/app-binding-v2.json --quote ../evidence/app-binding-v2.quote.bin --records <box>/records/20261212T144358Z-paidmodel-808bcb.jsonl --rpc <box>/rpc`
exits 0 with 21 checks. A run whose records name another hash fails.

**What it proves:** the probes that caught the cheat are the ones the sealed machine held. **What it does not prove:** the
prompts are secret from providers, not from us. The TD admits our SSH as root, and the pool hash is software-asserted
like the file hashes.

## Not yet defended: honest limits

- **Spot checks are probabilistic.** At q = 0.25, a provider that always cheats survives 3 calls with probability 0.75³ ≈ 42%, and survives 11 calls 4.2% of the time (`intentlock/spotcheck.py:9-11`). The live demo checks every call to `sneaky` and labels it as a demo. A sneaky shop is paid for each call before it is caught: one call (0.01 SOL) in `c3c9b3`.
- **The probe set is private but not sealed from us.** The default pool is ModelProof's public reference. The live box
  now uses a private pool, hashed inside the TD and bound into the v2 quote, but our own root SSH can read it. The
  passport does not commit to its hash yet (`spotcheck.py:12-15`).
- **Our own validator, not devnet.** The live runs post to our own Solana validator, and every record says so (`"cluster": "own Solana validator, not devnet"`, `chain.py:37`). This includes the verifier program `JfLi…`, the AttestedSignerAccount `9arXR…` and the passport tx. Anyone can check these through the demo's read-only `/rpc`, but not on a public cluster.
- **The official devnet consumer is a placeholder for TDX.** The organisers' devnet verifier `EKfH…` has no TDX backend policy yet. Their reference consumer `A5cS…` has no TDX path, so it rejects every real enclave. Neither can yet show our key as attested on devnet.
- **RPC trust.** Verify believes the single RPC it asks. A lying RPC can hide or invent the transactions and the AttestedSignerAccount. Ask a second RPC to cross-check.
- **The signer is narrowed, not safe.** Anyone holding the bearer token can still make the signer pay a listed payee up to 0.01 SOL per transaction, with no per-run limit (signer docstring).
- **Truncation.** `prev_sha256` catches a dropped, changed or reordered record, but not the last records of a run being withheld. Only the on-chain memos show a run's full length.
- **The attestation label was trusted from the record.** Run `c3c9b3` was made without `INTENTLOCK_ENCLAVE`, so its records say "software key" for the TDX-enrolled key. The fix, which reads the label from the AttestedSignerAccount on chain, is in review (branch `zeus/verify-onchain-label`).

No keys, tokens or secrets are in this file or this repo. Keys live outside the repo with mode 600, and the sealed key never leaves the TDX machine.
