// node tests/test_attest_page.mjs: the page's decoder against the real AttestedSignerAccount bytes in evidence/.
import fs from "node:fs";
import assert from "node:assert/strict";
const page = fs.readFileSync(new URL("../" + (process.argv[2] || "web/attest.html"), import.meta.url), "utf8");   // node tests/test_attest_page.mjs site/attest.html: the Pages copy
const src = page.slice(page.indexOf("// ---- decoder (attest:begin) ----"), page.indexOf("// ---- decoder (attest:end) ----"));
const { decodeSigner, SIGNER_DISCRIMINATOR, windowAt } = new Function(src + "; return { decodeSigner, SIGNER_DISCRIMINATOR, windowAt };")();
const ev = JSON.parse(fs.readFileSync(new URL("../evidence/20261212T140608Z-paidmodel-704707-transactions.json", import.meta.url), "utf8"));
const acc = ev.attested_signer_account.value;
const r = decodeSigner(Uint8Array.from(Buffer.from(acc.data[0], "base64")));
assert.equal(acc.owner, "JfLiYaRD5cAuuXkhwqfRi65BkYvMCnsEkPUY25KESvi");
assert.equal(r.discriminator, SIGNER_DISCRIMINATOR);
assert.equal(r.signer, "4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62");
assert.equal(r.enclave_type, 5); assert.equal(r.platform, "Intel TDX");
assert.equal(r.measurement, "00ed53d86864535ad00ca2c22b9bba94818ee38623b317d459afe76f0dbd6fff" + "0".repeat(32));
assert.equal(r.tcb_version, 0n); assert.equal(r.registered_slot, 2148n); assert.equal(r.expires_slot, 218148n);
assert.throws(() => decodeSigner(new Uint8Array(153)));
// the window at a clock: after expiry the account says "expired", and a payment is judged at its own tx's slot and time
const exp = Number(r.expires_unix_timestamp);
assert.equal(windowAt(r, 300000n, exp + 86400), "expired"); assert.equal(windowAt(r, 20000n, exp), "expired");
assert.equal(windowAt(r, 2500, exp - 86400), "live"); assert.equal(windowAt(r, 2147, exp - 86400), "not yet");
assert.equal(windowAt(r, 2500, -1), "expired"); assert.equal(windowAt(r, 2500, null), "live");
assert.equal(windowAt({ ...r, expires_slot: 0n }, 2500, exp - 86400), "revoked");
assert.ok(page.includes('"  (expired, valid when it signed: see the payment check below)"'));
console.log("attest page decoder OK", r.signer, r.platform, r.registered_slot, r.expires_slot, r.chip_id_hash.slice(0, 16), r.bump, r.expires_unix_timestamp);
