// Cases for verify.html's attestation block (the real 9arXR account on our own validator, not devnet).
// tests/test_verify_html.py prepends the block from web/verify.html and runs this with node.
const assert = (c, m) => { if (!c) { console.error("FAIL", m); process.exit(1); } };
const A = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
function b58(s) { let n = 0n; for (const c of s) n = n * 58n + BigInt(A.indexOf(c)); const o = []; while (n > 0n) { o.unshift(Number(n % 256n)); n /= 256n; } for (const c of s) { if (c !== "1") break; o.unshift(0); } return new Uint8Array(o); }
const VERIFIER = "JfLiYaRD5cAuuXkhwqfRi65BkYvMCnsEkPUY25KESvi", PDA = "9arXRaJKRLrzWufW9UxDbwNgGvT8sxzuHmzQ9cNunB8R";
const SEALED = "4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62", SOFT = "7wKmugGZBbregk9K1GyzoMWPBjkpZZbrYVCmzuxeaNvA";
const DATA = "K/9yKOkcf+4v2o3p3ngXFqxhzo1LGCNe0BjrQ3zQY7xn7iPfyvMhxwUA7VPYaGRTWtAMosIrm7qUgY7jhiOzF9RZr+dvDb1v/wAAAAAAAAAAAAAAAAAAAABlmG17tPLmxH0VXN4irEk1siGkrcF0YwxkcR5e2o7nmAAAAAAAAAAAZAgAAAAAAAAkVAMAAAAAAP+xoh5rAAAAAA==";
const acc = { owner: VERIFIER, data: [DATA, "base64"] };
const raw = Uint8Array.from(atob(DATA), c => c.charCodeAt(0)), expiresUnix = Number(new DataView(raw.buffer).getBigInt64(146, true));
// a fake RPC: the account lives only at 'at'; the clock is (slot, time)
const chain = ({ at = PDA, account = acc, slot = 8327, time = 1797085098, fail } = {}) => async (m, p) => {
  if (fail === m) throw Error("RPC 503");
  if (m === "getAccountInfo") return { value: p[0] === at ? account : null };
  if (m === "getSlot") return slot;
  if (m === "getBlockTime") return time;
};
const claim = { mode: "tdx", attested_signer_pda: PDA, label: "Intel TDX: key born in the sealed machine" };
(async () => {
  const [addr, bump] = await signerPda(b58(SEALED), b58(VERIFIER));
  assert(b58enc(addr) === PDA && bump === raw[145], "canonical PDA derived from the verifier and the key");
  let k = await attestedKey(SEALED, chain(), VERIFIER, b58);
  assert(k.state === "tdx" && k.registered === 2148n && k.expires === 218148n, "real account is live");
  assert(keyLabel(k).startsWith("Intel TDX sealed key (on-chain attestation 9arXR") && tdxClaim(claim, k)[0], "TDX label and claim pass");
  for (const [name, opts] of [["expired slot", { slot: 218149 }], ["before registration", { slot: 2147 }], ["expired unix", { time: expiresUnix }], ["wrong owner", { account: { ...acc, owner: "11111111111111111111111111111111" } }]]) {
    k = await attestedKey(SEALED, chain(opts), VERIFIER, b58);
    assert(k.state === "none" && !tdxClaim(claim, k)[0] && keyLabel(k).startsWith("not hardware-attested"), name);
  }
  k = await attestedKey(SEALED, chain({ at: "9arXRaJKRLrzWufW9UxDbwNgGvT8sxzuHmzQ9cNunB8S" }), VERIFIER, b58);
  assert(k.state === "none", "a copy of the account at another address is not read");
  k = await attestedKey(SEALED, chain(), VERIFIER, b58);
  assert(!tdxClaim({ ...claim, attested_signer_pda: SOFT }, k)[0], "record naming a wrong PDA fails");
  assert(!tdxClaim({ mode: "tdx", label: claim.label }, k)[0], "record claiming TDX with no PDA fails");
  for (const [name, opts] of [["null block time", { time: null }], ["RPC error", { fail: "getAccountInfo" }], ["clock RPC error", { fail: "getBlockTime" }]]) {
    k = await attestedKey(SEALED, chain(opts), VERIFIER, b58);
    assert(k.state === "unverified" && keyLabel(k).startsWith("unverified") && !keyLabel(k).includes("Intel TDX") && !tdxClaim(claim, k)[0], name);
  }
  k = await attestedKey(SOFT, chain(), VERIFIER, b58);
  assert(k.state === "none" && !keyLabel(k).includes(claim.label), "software key labelled from the lookup, not the record");
  // the window is judged at the record's own tx: a key expired now still passed for a record signed inside it
  const past = { slot: 300000, time: expiresUnix + 86400 };
  k = await attestedKey(SEALED, chain(past), VERIFIER, b58);
  assert(k.state === "none" && k.why.includes("not live now"), "now past expiry, no tx: not live");
  const read = await readKey(SEALED, chain(past), VERIFIER, b58);
  assert(read.state === "tdx" && !("slot" in read), "the account read itself has no clock");
  k = keyAt(read, { slot: 2500, time: expiresUnix - 86400 });
  assert(k.state === "tdx" && tdxClaim(claim, k)[0] && tdxClaim(claim, k)[1].includes("its tx slot 2500"), "signed inside the window: passes after expiry");
  for (const [name, at] of [["tx after expiry slot", { slot: 218149, time: expiresUnix - 1 }], ["tx after expiry time", { slot: 2500, time: expiresUnix }], ["tx before enrolment", { slot: 2147, time: expiresUnix - 86400 }]]) {
    k = keyAt(read, at);
    assert(k.state === "none" && k.why.includes("when this record was signed") && !tdxClaim(claim, k)[0], name);
  }
  assert(keyAt(read, { slot: 2500, time: null }).state === "unverified", "tx with no block time: unverified");
  const revoked = Uint8Array.from(raw); revoked.fill(0, 137, 145);
  k = await readKey(SEALED, chain({ account: { ...acc, data: [btoa(String.fromCharCode(...revoked)), "base64"] } }), VERIFIER, b58);
  assert(k.state === "none" && k.why.includes("revoked") && keyAt(k, { slot: 2500, time: expiresUnix - 86400 }).state === "none", "revoked: fails even at a tx inside the window");
  k = await readKey(SEALED, chain({ at: "11111111111111111111111111111111" }), VERIFIER, b58);
  assert(k.state === "none" && keyAt(k, { slot: 2500, time: expiresUnix - 86400 }).state === "none", "closed account: fails at any clock");
  const sealedKey = { tdx: true }, none = { mode: "none" };
  assert(staleNote(sealedKey, none, SEALED, "20261212T142132Z-paidmodel-c3c9b3").startsWith("This run's own 'no enclave' field is a stale label") && staleNote(sealedKey, none, SEALED, "20261212T142132Z-paidmodel-c3c9b3").includes("signed by 4DoTEm…"), "before 14:59Z: stale label");
  assert(staleNote(sealedKey, none, SEALED, "20261212T150102Z-paidmodel-abcdef") === "The chain lookup at run time did not confirm the enrolment; the signer check above is the current answer.", "after 14:59Z: not called stale");
  assert(staleNote(sealedKey, { mode: "tdx" }, SEALED, "20261212T142132Z-x") === "" && staleNote({ tdx: false }, none, SEALED, "20261212T142132Z-x") === "", "tdx run or unsealed key: no line");
  console.log("attestation cases: all pass;", keyLabel(await attestedKey(SEALED, chain(), VERIFIER, b58)));
})();
