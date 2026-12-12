## On the organisers' official devnet programs

The sealed key `4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62` signed and paid for both transactions (checked with getTransaction on https://api.devnet.solana.com):

| Program | Instruction | Slot | Result | Transaction |
|---|---|---|---|---|
| Verifier `EKfHCTnsbRQfURsdmzkmuoxUx7DVt8WsQ5X7t49ZZZh` | issue_tdx_challenge | 532299025 | succeeded | [open](https://explorer.solana.com/tx/51Hc8NEqXAK4fRnKjU9QGLT4acpRu4JGoQ2Rba21NZKremd3xzXJAK2BmmGp6Gsmv8uH2pKAGiq8oGsGxnMqo7tr?cluster=devnet) |
| Reference consumer `A5cSGHXvQmAejZSVu3D1HwMuaVBJnrt2khz7GVy4cUZZ` | execute_session_action | 532299068 | refused: `InstructionError [0, IncorrectProgramId]` | [open](https://explorer.solana.com/tx/DDpLvr1Ron3NdCV4hc4pZNZsHfDvFYGZ2vKZAFeBeKhSFJkyG3oDDrKr6in14FkuLHfUsgUBnVdZTQeMhq7LnQe?cluster=devnet) |

**What this proves:** the sealed key transacts with the official devnet verifier, and the official consumer fails closed for a key the official verifier has not attested.
**What it does not prove:** attestation on devnet. The official verifier has no Intel TDX policy yet (its TDX BackendPolicy account `2bo7bPrmegUuxdK9wXzWdeD8yLR721nBVHfGe2xYmVaN` does not exist), so the key has no AttestedSignerAccount there. Its attestation is on our own validator (account `9arXR...`, above).
