// node tests/test_attest_page.mjs: the page's decoder against the real AttestedSignerAccount bytes in evidence/.
import fs from "node:fs";
import assert from "node:assert/strict";
const page = fs.readFileSync(new URL("../web/attest.html", import.meta.url), "utf8");
const src = page.slice(page.indexOf("// ---- decoder (attest:begin) ----"), page.indexOf("// ---- decoder (attest:end) ----"));
const { decodeSigner, SIGNER_DISCRIMINATOR } = new Function(src + "; return { decodeSigner, SIGNER_DISCRIMINATOR };")();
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
console.log("attest page decoder OK", r.signer, r.platform, r.registered_slot, r.expires_slot, r.chip_id_hash.slice(0, 16), r.bump, r.expires_unix_timestamp);
