// build-attest's test vector for verify.html's attested-signer block (the real 9arXR account on our own validator, not devnet).
// tests/test_verify_html.py prepends the block from web/verify.html and runs this with node.
// test vector: the real 9arXR account on our own validator (not devnet), slot 8327
const assert = (c, m) => { if (!c) { console.error("FAIL", m); process.exit(1); } };
const A = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
function b58(s) { let n = 0n; for (const c of s) n = n * 58n + BigInt(A.indexOf(c)); const o = []; while (n > 0n) { o.unshift(Number(n % 256n)); n /= 256n; } for (const c of s) { if (c !== "1") break; o.unshift(0); } return new Uint8Array(o); }
const VERIFIER = "JfLiYaRD5cAuuXkhwqfRi65BkYvMCnsEkPUY25KESvi", PDA = "9arXRaJKRLrzWufW9UxDbwNgGvT8sxzuHmzQ9cNunB8R";
const acc = { owner: VERIFIER, data: ["K/9yKOkcf+4v2o3p3ngXFqxhzo1LGCNe0BjrQ3zQY7xn7iPfyvMhxwUA7VPYaGRTWtAMosIrm7qUgY7jhiOzF9RZr+dvDb1v/wAAAAAAAAAAAAAAAAAAAABlmG17tPLmxH0VXN4irEk1siGkrcF0YwxkcR5e2o7nmAAAAAAAAAAAZAgAAAAAAAAkVAMAAAAAAP+xoh5rAAAAAA==", "base64"] };
const sealed = b58("4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62"), other = b58("7wKmugGZBbregk9K1GyzoMWPBjkpZZbrYVCmzuxeaNvA");
let r = attestedSigner(acc, sealed, 8327, VERIFIER);
assert(r.ok && r.registered === 2148n && r.expires === 218148n, "real account passes");
assert(!attestedSigner(acc, other, 8327, VERIFIER).ok, "other signer");
assert(!attestedSigner({ ...acc, owner: "11111111111111111111111111111111" }, sealed, 8327, VERIFIER).ok, "wrong owner");
assert(!attestedSigner(acc, sealed, 218148, VERIFIER).ok && !attestedSigner(acc, sealed, 2147, VERIFIER).ok, "slot window");
assert(!attestedSigner(null, sealed, 8327, VERIFIER).ok, "no account");
const rpc = (acct) => async (m) => m === "getSlot" ? 8327 : { value: acct };
const att = { attested_signer_pda: PDA, mode: "none", label: "no enclave: a software key on the host, not hardware-attested" };
(async () => {
  const a = await signingKeyLabel({ signer: "4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62" }, att, rpc(acc), VERIFIER, b58);
  assert(a.tdx && a.label.startsWith("Intel TDX sealed key (on-chain attestation 9arXR"), "c3c9b3-style record labelled TDX from chain");
  const s = await signingKeyLabel({ signer: "7wKmugGZBbregk9K1GyzoMWPBjkpZZbrYVCmzuxeaNvA" }, att, rpc(null), VERIFIER, b58);
  assert(!s.tdx && s.label === att.label, "software key keeps the record's label");
  console.log("attested-signer label: all checks pass;", a.label);
})();
