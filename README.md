![PaidModel. Pay for the model you asked for.](docs/assets/banner.png)

# PaidModel

**Your agent only pays for the model it was sold.**

Superteam Earn, ComputeWorks hackathon, Track 3 (confidential compute on Solana).

## What we're doing

- **The problem:** Ada's support agent buys answers from Qwen3-1.7B, an open-weight model, per call, from whichever GPU shop is cheapest. Any shop can claim any model, and a cheaper 0.6B sibling or a 4-bit copy looks the same from outside.
- **ModelProof** checks the shop before the first payment: hidden test questions (probes) whose answers fingerprint the real model. More probes are hidden among paid calls afterwards, so a shop that swaps models later is caught.
- **IntentLock** is the payment gate. It fixes who may be paid and how much from Ada's own task, before the agent reads anything untrusted, so a poisoned document cannot add a new payee.
- **A sealed referee signs every decision.** The signing key was born inside an Intel TDX machine (hardware that keeps the key secret even from the machine's owner) and is registered on chain, so a record signed by it came from the referee, not from someone editing logs.
- **One Solana transaction per paid call** splits the money three ways (shop 80%, model owner 10%, data owner 10%) and carries the signed decision. A refusal is recorded too, with 0 SOL moved.

## How it fits together

C4 view: people and outside systems in grey, PaidModel's own parts in blue.

```mermaid
flowchart LR
  classDef person fill:#08427b,stroke:#052e56,color:#fff
  classDef box fill:#1168bd,stroke:#0b4884,color:#fff
  classDef ext fill:#8a8a8a,stroke:#6b6b6b,color:#fff

  ada["<b>Ada's support agent</b><br/>[person's software]<br/>wants model answers, pays per call"]:::person
  shops["<b>GPU shops</b><br/>[external systems]<br/>each claims to serve Qwen3-1.7B"]:::ext
  owner["<b>Model owner</b><br/>[person]<br/>signs the model passport"]:::person
  dataowner["<b>Data owner</b><br/>[person]<br/>paid for the training data"]:::person

  subgraph pm["PaidModel"]
    harness["<b>IntentLock harness</b><br/>[container: Python]<br/>holds the wallet, approves payees and caps"]:::box
    checker["<b>ModelProof checker</b><br/>[container: Python]<br/>hidden-probe fingerprint, before and after paying"]:::box
    signer["<b>Sealed signer</b><br/>[container: Intel TDX machine]<br/>signs decisions; pays only approved payees"]:::box
    verify["<b>Verify page and CLI</b><br/>[container: browser JS, Python]<br/>anyone re-checks every record"]:::box
  end

  subgraph sol["Our own Solana validator, not devnet"]
    attest["<b>Attestation program JfLi...</b><br/>account 9arXR... says the key is sealed"]:::ext
    tx["<b>One transaction per paid call</b><br/>3-way split plus the signed decision"]:::ext
  end

  ada -->|"asks for an answer"| harness
  harness -->|"is this the real model?"| checker
  checker -->|"hidden probes"| shops
  harness -->|"sign and pay"| signer
  signer -->|"posts"| tx
  attest -.->|"vouches for the key"| signer
  tx -->|"80%"| shops
  tx -->|"10%"| owner
  tx -->|"10%"| dataowner
  verify -->|"reads"| tx
  verify -->|"reads"| attest
```

## Results

| What happened in the live run | Result | Run |
|---|---|---|
| The real model's shop was paid, each call one transaction with the 3-way split | **3/3 paid** | `20261212T140608Z-paidmodel-704707` |
| Fake shops (a cheaper 0.6B sibling and a 4-bit copy) were refused before payment | **3/3 refused each, 0 SOL** | `20261212T140608Z-paidmodel-704707` |
| A sneaky shop passed the first check and then swapped models; the hidden probes caught it | **paid once, then 3 refused** | `20261212T140608Z-paidmodel-704707` |

In a separate measurement over 64 trials each, the check caught the sibling and the 4-bit copy every time and never refused the honest shop ([details](docs/DETAILS.md)).

## Try it, verify it

- **Live demo:** http://136.71.64.250:8080/ (the village arena, with a Try attack box for your own poisoned text).
- **In your browser:** [re-check all 15 signed records of the live run](http://136.71.64.250:8080/verify.html?record=/records/20261212T140608Z-paidmodel-704707.jsonl&rpc=/rpc&signer=4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62&run=20261212T140608Z-paidmodel-704707).
- **On any laptop with [uv](https://docs.astral.sh/uv/)**, one command (exit 0 means every check passed; about 30 s):

```sh
uvx --from git+https://github.com/atiladeokegab/computeworks-dec12@devin2/chain intentlock-chain verify https://raw.githubusercontent.com/atiladeokegab/computeworks-dec12/devin2/chain/records/20261212T140608Z-paidmodel-704707.jsonl --rpc http://136.71.64.250:8080/rpc --expect-signer 4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62 --expect-run 20261212T140608Z-paidmodel-704707
```

It checks each record's hash, signature and link to the record before it, the sealed key's on-chain registration, and that each transaction moved exactly the amounts the record names.

## Honest limits

- **Our own Solana validator, not devnet:** devnet faucets were closed on event day. Anyone can read it through the demo's read-only RPC.
- **Spot checks are probabilistic** and the reference probes are public; production would use private, rotating probe pools.
- **The sealed key is registered on our own copy of the attestation program:** the organisers' official verifier has no Intel TDX policy yet.

## Links

[Full write-up](docs/DETAILS.md) · [Threat model: SECURITY.md](SECURITY.md) · [Solana evidence: SOLANA.md](docs/evidence/SOLANA.md) · [Signed decision log](docs/evidence/20261212T140608Z-paidmodel-704707.jsonl) · [Deck](docs/deck/index.html) ([PDF](docs/paidmodel.pdf))
