# PaidModel deck: story spine and linking plan

Pitch: slides 0-9, about 3 minutes spoken, with about 2 minutes of live demo at slide 4. Slides 10-15 are for questions.

## Story spine (one sentence per slide; each follows with but / so / therefore)

| # | Act | Sentence |
|---|---|---|
| 0 | Ethos | The same model name is sold by many hosts, but they are not the same model: Kimi K2 scored 100% on its official API and 85.8-87.1% at some resellers, in a $106B market heading for $255B. |
| 1 | Ethos | So meet Ada: her agent pays per answer, and every shop's sign says Qwen3-1.7B. |
| 2 | Ethos | But with no check, the same agent paid two fake shops and a stranger (0.14 SOL, dry run). |
| 3 | Logos | Therefore PaidModel puts four checks around every paid call: ModelProof, IntentLock, one Solana transaction, spot checks. |
| 4 | Logos | So the real shop is paid and the fake walks out, in one transaction split three ways. |
| 5 | Logos | But why trust the payer? Because the key that pays was born in an Intel TDX VM; our sealed key transacts with the official devnet verifier; the official consumer refuses it until the organisers add a TDX policy. |
| 6 | Logos | And it is measured: cheaper models failed 64 of 64 probes, the honest shop was never refused, and a cheat lasting ten calls has a 6.8% chance. |
| 7 | Pathos | So a verified tier can be sold: agent platforms first (1% of verified spend, same tx), then GPU marketplaces ($499/month per endpoint), then model owners (passport free). |
| 8 | Pathos | Therefore, back to Ada: her agent paid the real shop, refused two fakes and caught a cheat. Your agent only pays for the model it was sold. |
| 9 | Pathos | So try to trick it yourself (QR). |
| 10 | After | Built open: the repo and the open pieces (Qwen3, Solana, Intel TDX, the Solana Foundation verifier). |
| 11-15 | After | One slide per judging criterion, quoted as the kicker, each with its evidence drawn. |

## Linking plan

| Object | Slides | What each click changes |
|---|---|---|
| The coin (`#coin` in `#world`): Ada's money | 1-5, 7-8 | 1: appears by Ada, then moves to the shops on "did it get the model?" · 2: moves to Ada's agent, then into a fake shop and turns red · 3: back to gold at the start of the track, then stops at each check on each click · 4: into the real shop; on the receipt step it splits into three coins (shop 0.008, model owner 0.001, data owner 0.001) · 5: the three merge into the sealed key · 6: leaves (measurement slide) · 7: walks the market path, one payer per click, past Ada's agent, the shop row and the model owner's house from the village · 8: lands in the VERIFIED shop and turns green · 9: leaves |
| The track (line plus nodes) | 3, 7 | It fills green node by node as the coin passes. The market path on 7 repeats the shape of the checks track on 3 |
| Kimi K2 bars | 0, 11 | 0: the bars, then the market bars on the click · 11: the same bars as criterion evidence |
| Village screenshots | 1, 2, 4, 8, 11-13 | The same village from start (1) to without (2) to inside the shops (4) to the end (8) |

Stands alone: 6 (measured; the probe walls are the object), 9 (try it), 10 (built open).
