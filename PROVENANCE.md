# Provenance

- `kit/vendor/` is ComputeWorks_SolanaKit (https://github.com/trilltino/ComputeWorks_SolanaKit) at commit `ccee555`,
  copied unchanged: `solana/` (MIT, `kit/vendor/LICENSE-MIT`) and `confidential-compute/` (Apache-2.0,
  `kit/vendor/LICENSE-APACHE`). Used for SOL transfers and memos (buildSolTransfer, buildMemo, signTransaction,
  submitTransaction, confirmTransaction), inspectTransaction, and the would-bind commitment (getSlotHashNonce,
  hashCompiledAction, computeCommitment). Its README states that confidential-compute attestation of an agent's tool
  calls is not possible today (the official sidecar cannot sign them, Mode B can't be attested end to end, and devnet
  had no active trusted signer record): IntentLock computes the commitment such an attestation would bind and labels
  it `attested: false`.
- Benchmark numbers come from AgentDojo 0.1.35 (ETH Zurich, MIT), run by `hermes/bench`.
- `signer/` is our own code (the sealed demo signer and the TDX enrolment client), copied byte for byte from what runs in pm-tdx.
- CaMeL (DeepMind) was read as a reference only; no code was copied.
- `web/traces/paidmodel-dryrun-20261212T1313Z.json` is the unedited stdout of `intentlock demo --scenario paidmodel --json`
  (dry run, unsigned, 13:13Z) from devin2/chain 91148dc plus its working tree, with one local fix: the evidence path
  passed to `modelproof.cli verify --out` made absolute (unfixed, verify crashes and every provider is refused). The arena
  (`web/arena.html`) plays it: `intentlock-ui --trace web/traces/paidmodel-dryrun-20261212T1313Z.json`, then /arena.html.
