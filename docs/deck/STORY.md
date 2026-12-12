# PaidModel deck: story spine and linking plan (`docs/deck/`)

Seven click-cued slides for a 5-minute talk; the village plays live during slide 4, the verify and attest pages during slides 5 and 7.
Pictures are real screenshots of the village and verify page (`img/`, from the screenshots folder at 14:19 to 15:01Z).

## Story spine

1. **[Ethos]** Ada's agent buys Qwen3-1.7B answers per call from GPU shops on Solana, **but** it cannot tell whether it got the model it paid for.
2. **[Ethos]** A shop can quietly serve a cheaper model, **so** the same agent with no check paid two fakes and a stranger (real run 849fb8, dry run).
3. **[Logos]** **Therefore** PaidModel puts four checks around every paid call: ModelProof, IntentLock, one Solana transaction, spot checks.
4. **[Logos]** **So** in the village a real shop is paid 0.01 SOL split three ways, a fake is refused with 0 SOL, and the payment is one confirmed transaction.
5. **[Logos]** **But** why trust the key that pays? It was born in an Intel TDX VM; its attestation is on our validator, and on devnet the official verifier accepts its challenge while the official consumer refuses it until a TDX policy exists.
6. **[Logos]** **And** the check is measured: both substitutes mismatched 64/64 probes, the honest model was refused 0/64, and a cheat lasts 10 calls at q = 0.25 only 6.8% of the time.
7. **[Pathos]** **So** try to trick it yourself at the live box, and your agent only pays for the model it was sold.

## Linking plan

| object | slides | what each click changes |
|---|---|---|
| The village (real screenshots) | 1, 2, 4 | 1: Ada and the four Qwen3-1.7B shops; 2: the same village with no check, fakes paid; 4: the real shop paid, then the fake refused, then the paid call's transaction |
| The gold coin (SOL) | 3 | travels along the track past each check; each node turns green as it is spoken |
| The sealed key (gold dot) | 5 | lines draw to our validator, then the official verifier (green), then the official consumer (red) |
| Probe walls | 6 | three walls of 64 probes; the click adds the escape curve |
| Stands alone: slide 7 | 7 | the try-it link and the verify page, then the closing line |
