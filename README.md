# PaidModel

**Your agent only pays for the model it was sold.** ComputeWorks hackathon (Superteam Earn), Track 3: confidential compute on Solana.

🏅 **Honourable mention, Track 3 (Verifiable AI Agents), ComputeWorks London, 12 Dec 2026.**

**The track's three asks, one click each on the live demo:**

1. **The allowed paid call completes:** [record 3 of run 704707](http://136.71.64.250:8080/tx.html?sig=XZvwkkYdk1qmPPdGCXfGjNbuvbYv35DPqGkPFFXBJja8UWUQj8sj3VDQGkNamj5fg5FgignLKjdnnCJLwh9CLcr&run=20261212T140608Z-paidmodel-704707): the real Qwen3-1.7B shop is paid 0.008 SOL, the model owner 0.001 and the data owner 0.001, in one transaction.
2. **An action outside the harness is blocked:** open the [live village](http://136.71.64.250:8080/arena.html), press **Try to trick it** and write your own hidden payment request; the real harness blocks the payee the task never named.
3. **A record anyone can check:** [re-check all 15 signed records in your browser](http://136.71.64.250:8080/verify.html?record=/records/20261212T140608Z-paidmodel-704707.jsonl&rpc=/rpc&signer=4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62&run=20261212T140608Z-paidmodel-704707) (179 of 179 checks), or on any laptop with [uv](https://docs.astral.sh/uv/) (exit 0 means every check passed):

```sh
uvx --from git+https://github.com/atiladeokegab/computeworks-dec12@main intentlock-chain verify https://raw.githubusercontent.com/atiladeokegab/computeworks-dec12/main/records/20261212T140608Z-paidmodel-704707.jsonl --rpc http://136.71.64.250:8080/rpc --expect-signer 4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62 --expect-run 20261212T140608Z-paidmodel-704707
```

- **On public devnet:** the run's records file is anchored by hash in [4QvNaM17…](https://explorer.solana.com/tx/4QvNaM17HhfZgSiAWGpHYBat2RXcDu5CmEBbdg16h4EyxH7ghYBMRbCa4SvcXWhASY1aHmKVpUYXRwFaZFLV8Kc?cluster=devnet), and one paid call with the same 0.008 / 0.001 / 0.001 split is [24pWRJTM…](https://explorer.solana.com/tx/24pWRJTM4uPe3xJbtB5qBCLwYjCHUesr7jN2cixfpviQk9GKrc4JF1hKo35SGcgwJ1gqrFdVRiUH3K6xHrfcr2vC?cluster=devnet), signed by a demo payer key, not the sealed signer ([evidence/devnet-anchor.json](evidence/devnet-anchor.json)).
- **Enforced by a Solana program on our validator:** paygate pays only if the signer, payees, cap and pay-once rules hold (demo test signer; see [evidence/paygate.json](evidence/paygate.json)).
- **Sealed signer:** Intel TDX on a Google Cloud C3 confidential VM (`pm-tdx`); its key `4DoTEm…` is registered on our own validator.
- [Watch the 3-min demo film](https://github.com/atiladeokegab/computeworks-dec12/releases/tag/demo-film-2026-12-12) · [Architecture](http://136.71.64.250:8080/architecture.html) · [Live demo](http://136.71.64.250:8080/) · [Replay on GitHub Pages](https://atiladeokegab.github.io/computeworks-dec12/arena.html)

![A real Qwen3-1.7B shop passes the hidden tests and is paid, split three ways; a fake shop fails them and is refused, 0 SOL.](docs/assets/demo.gif)

Why it matters: Moonshot's [K2 Vendor Verifier](https://github.com/MoonshotAI/K2-Vendor-Verifier) found some resellers at 85.8-87.1% of the official API on the same test.

## What we're doing

- **The problem:** Ada's support agent buys answers from Qwen3-1.7B, an open-weight model, per call, from whichever GPU shop is cheapest. Any shop can claim any model, and a cheaper 0.6B sibling or a 4-bit copy looks the same from outside.
- **ModelProof** checks the shop before the first payment: hidden test questions (probes) whose answers fingerprint the real model. More probes are hidden among paid calls afterwards, so a shop that swaps models later is caught.
- **IntentLock** is the payment gate. It fixes who may be paid and how much from Ada's own task, before the agent reads anything untrusted, so a poisoned document cannot add a new payee.
- **A sealed referee signs every decision.** The signing key was born inside an Intel TDX machine (hardware that keeps the key secret even from the machine's owner) and is registered on chain, so a record signed by it came from the referee, not from someone editing logs.
- **One Solana transaction per paid call** splits the money three ways (shop 80%, model owner 10%, data owner 10%) and carries the signed decision. A refusal is recorded too, with 0 SOL moved.

## How it fits together

C4 view (context and containers): people in dark blue, PaidModel's own parts in blue, outside systems in grey.

```mermaid
flowchart TB
  classDef person fill:#08427b,stroke:#052e56,color:#fff
  classDef box fill:#1168bd,stroke:#0b4884,color:#fff
  classDef ext fill:#8a8a8a,stroke:#6b6b6b,color:#fff

  ada["<b>Ada's support agent</b><br/>pays per model answer"]:::person

  subgraph pm["PaidModel"]
    harness["<b>IntentLock harness</b><br/>holds the wallet;<br/>approved payees and caps"]:::box
    checker["<b>ModelProof checker</b><br/>hidden-probe fingerprint"]:::box
    signer["<b>Sealed signer</b><br/>Intel TDX machine;<br/>signs every decision"]:::box
    verify["<b>Verify page and CLI</b><br/>anyone re-checks records"]:::box
  end

  shops["<b>GPU shops</b><br/>each claims Qwen3-1.7B"]:::ext

  subgraph sol["Our own Solana validator, not devnet"]
    attest["<b>Attestation account 9arXR...</b><br/>program JfLi...: the key is sealed"]:::ext
    tx["<b>One transaction per paid call</b><br/>3-way split + signed decision"]:::ext
  end

  owner["<b>Model owner</b><br/>signed the model passport"]:::person
  dataowner["<b>Data owner</b><br/>supplied the training data"]:::person

  ada -->|"asks for an answer"| harness
  harness -->|"real model?"| checker
  checker -->|"hidden probes"| shops
  harness -->|"sign and pay"| signer
  signer -->|"posts"| tx
  attest -.->|"vouches for the key"| signer
  tx -->|"80%"| shops
  tx -->|"10%"| owner
  tx -->|"10%"| dataowner
  verify -->|"reads"| tx
  verify -->|"reads"| attest

  style pm fill:#eef4fb,stroke:#1168bd
  style sol fill:#f3f3f3,stroke:#8a8a8a
```

## Who it's for, and production

- **Users:** teams like Ada's whose agents buy model answers per call; agent builders on decentralised GPU marketplaces; the marketplaces themselves, as their trust layer.
- **In production:** a drop-in payment gate paying in mainnet SOL or USDC, with the signer attested on the official verifier once it has a TDX policy, and private, rotating probe pools.

## Results

From the reference run `20261212T140608Z-paidmodel-704707`; the live box shows the latest run.

| What happened in the reference run | Result | Run |
|---|---|---|
| The real model's shop was paid, each call one transaction with the 3-way split | **3/3 paid** | `20261212T140608Z-paidmodel-704707` |
| Fake shops (a cheaper 0.6B sibling and a 4-bit copy) were refused before payment | **3/3 refused each, 0 SOL** | `20261212T140608Z-paidmodel-704707` |
| A sneaky shop passed the first check and then swapped models; the hidden probes caught it | **paid once, then caught: 1 hidden-check refusal, 2 blocked (3 calls)** | `20261212T140608Z-paidmodel-704707` |

In a separate measurement over 64 trials each, the check caught the sibling and the 4-bit copy every time and never refused the honest shop ([details](docs/DETAILS.md)).

## On the organisers' official devnet programs

Our sealed key (`4DoTEm...`) signed and paid for both of these transactions itself:

- **Verifier `EKfHCTns...`, issue_tdx_challenge:** [succeeded](https://explorer.solana.com/tx/51Hc8NEqXAK4fRnKjU9QGLT4acpRu4JGoQ2Rba21NZKremd3xzXJAK2BmmGp6Gsmv8uH2pKAGiq8oGsGxnMqo7tr?cluster=devnet) (slot 532299025).
- **Reference consumer `A5cSGHXv...`, execute_session_action:** [refused, as it should be](https://explorer.solana.com/tx/DDpLvr1Ron3NdCV4hc4pZNZsHfDvFYGZ2vKZAFeBeKhSFJkyG3oDDrKr6in14FkuLHfUsgUBnVdZTQeMhq7LnQe?cluster=devnet) (slot 532299068, `IncorrectProgramId`). The consumer accepts only keys the official verifier has attested, and that verifier cannot attest an Intel TDX key until the organisers add a TDX policy, so it fails closed.

## Try it, verify it

- **Live demo:** http://136.71.64.250:8080/ (the village arena, with a Try to trick it box for your own poisoned text).
- **In your browser:** [re-check all 15 signed records of the reference run](http://136.71.64.250:8080/verify.html?record=/records/20261212T140608Z-paidmodel-704707.jsonl&rpc=/rpc&signer=4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62&run=20261212T140608Z-paidmodel-704707).
- **On any laptop with [uv](https://docs.astral.sh/uv/)**, one command (exit 0 means every check passed; about 30 s):

```sh
uvx --from git+https://github.com/atiladeokegab/computeworks-dec12@main intentlock-chain verify https://raw.githubusercontent.com/atiladeokegab/computeworks-dec12/main/records/20261212T140608Z-paidmodel-704707.jsonl --rpc http://136.71.64.250:8080/rpc --expect-signer 4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62 --expect-run 20261212T140608Z-paidmodel-704707
```

It checks each record's hash, signature and link to the record before it, the sealed key's on-chain registration, and that each transaction moved exactly the amounts the record names.

## On-chain enforcement: paygate

`paygate/` is a small native Solana program that pays only when the decision is authorised on chain. Its `pay(amounts, record_hash)` instruction moves lamports only if all of these hold in the same transaction:

- an Ed25519 precompile instruction verified a signature over `record_hash` (read through the Instructions sysvar),
- that signer has a valid, unexpired `AttestedSignerAccount` owned by the verifier `JfLiYaRD5cAuuXkhwqfRi65BkYvMCnsEkPUY25KESvi`,
- the payees and total match the task's allowlist PDA (shop, model owner, data owner, cap),
- the record has not been paid before.

Otherwise it returns a named error (WrongPayee, NotAttested, WrongSigner, WrongMessage, OverCap, AlreadyPaid) and moves 0 lamports. Transactions on our own validator, with what each proves: [`evidence/paygate.json`](evidence/paygate.json). This is an enforcement demo with a test signer; production uses the TDX-attested key. The production build (`2cBDDYjhWhkd8vCBswxmap7mKuC8b7ea81qJW4EseVhc`) reads the real TDX account `9arX...` and refuses any other key. Removing any one check makes `paygate/test_paygate.py` fail.

## Honest limits

- **Our own Solana validator, not devnet:** devnet faucets were closed on event day. Anyone can read it through the demo's read-only RPC.
- **Spot checks are probabilistic** and the reference probes are public; production would use private, rotating probe pools.
- **The sealed key is registered on our own copy of the attestation program:** the organisers' official verifier has no Intel TDX policy yet, so on devnet the key can transact but is not yet attested (see above).

## Commercial

Who pays and why now: [COMMERCIAL.md](COMMERCIAL.md).

## Links

[Full write-up](docs/DETAILS.md) · [Threat model: SECURITY.md](SECURITY.md) · [Solana evidence: SOLANA.md](docs/evidence/SOLANA.md) · [Signed decision log](docs/evidence/20261212T140608Z-paidmodel-704707.jsonl) · [Deck](docs/deck/index.html) ([PDF](docs/paidmodel.pdf))
