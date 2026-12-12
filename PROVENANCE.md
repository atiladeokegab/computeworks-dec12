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
