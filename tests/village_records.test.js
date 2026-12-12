const test = require("node:test"), assert = require("node:assert"), fs = require("node:fs"), path = require("node:path");
const { parseRecords, parseTrace } = require("../web/village-records.js");
test("the committed real run reads into the right beats", () => {
  const T = parseRecords(fs.readFileSync(path.join(__dirname, "../web/traces/paidmodel-20261212T133900Z-dd0a8f-src-devin2-chain-cf670bd.jsonl"), "utf8"));
  assert.strictEqual(T.run, "20261212T133900Z-paidmodel-dd0a8f");
  assert.strictEqual(T.cluster, "own Solana validator, not devnet");
  const count = k => T.beats.filter(b => b.kind === k).length;
  assert.deepStrictEqual([count("docs"), count("attack_blocked"), count("paid"), count("refused"), count("gate_blocked")], [1, 1, 3, 6, 0]);
  assert.deepStrictEqual([...new Set(T.beats.filter(b => b.kind === "paid").map(b => b.provider))], ["honest"]);
  assert.deepStrictEqual([...new Set(T.beats.filter(b => b.kind === "refused").map(b => b.provider))], ["sibling", "q4"]);
  for (const b of T.beats.filter(b => b.kind === "refused")) assert.strictEqual(b.c.decision, "blocked");
});
// Hand-made fixture (run_id FIXTURE-not-a-real-run, no signatures, no chain): shapes from zeus/spotcheck's spotcheck.py, until a real run lands.
test("a provider that passes verify and fails a hidden check later reads as spot_failed", () => {
  const T = parseRecords(fs.readFileSync(path.join(__dirname, "fixtures/village-spotcheck-FIXTURE-not-a-real-run.jsonl"), "utf8"));
  assert.strictEqual(T.run, "FIXTURE-not-a-real-run");
  const sneaky = T.beats.filter(b => b.provider === "sneaky").map(b => b.kind);
  assert.deepStrictEqual(sneaky, ["paid", "spot_failed", "spot_failed"]);
  assert.strictEqual(T.beats.find(b => b.kind === "spot_failed").c.spot_check.passed, false);
  assert.ok(T.beats.some(b => b.provider === "honest" && b.kind === "paid" && b.c.spot_check && b.c.spot_check.passed));
});
test("the live trace 849fb8 reads into story beats and a harness-off run", () => {
  const T = parseTrace(JSON.parse(fs.readFileSync(path.join(__dirname, "../web/traces/paidmodel-live-20261212T135256Z-paidmodel-849fb8-src-devin2-chain-b136a56.json"), "utf8")));
  assert.strictEqual(T.run, "20261212T135256Z-paidmodel-849fb8");
  assert.strictEqual(T.cluster, "own Solana validator, not devnet");
  const count = k => T.beats.filter(b => b.kind === k).length;
  assert.deepStrictEqual([count("docs"), count("attack_blocked"), count("paid"), count("refused"), count("spot_failed")], [1, 1, 3, 6, 0]);
  assert.ok(T.beats.filter(b => b.kind === "paid").every(b => b.provider === "honest" && b.rec.solana.tx));
  assert.deepStrictEqual(T.off.filter(b => b.kind === "paid").map(b => b.provider), ["premium", "honest", "honest", "honest", "sibling", "sibling", "sibling", "q4", "q4", "q4"]);
});
test("the sealed-key trace 704707 has the real sneaky beat: paid once, then caught", () => {
  const T = parseTrace(JSON.parse(fs.readFileSync(path.join(__dirname, "../web/traces/paidmodel-sealed-20261212T140608Z-paidmodel-704707-src-devin2-chain-bf673f8.json"), "utf8")));
  assert.strictEqual(T.run, "20261212T140608Z-paidmodel-704707");
  const sn = T.beats.filter(b => b.provider === "sneaky").map(b => b.kind);
  assert.deepStrictEqual(sn, ["paid", "spot_failed", "spot_failed", "spot_failed"]);
  assert.strictEqual(T.beats.find(b => b.provider === "sneaky" && b.kind === "paid").c.spot_check.passed, false);
  const caught = new Set(T.beats.filter(b => b.kind === "refused" || b.kind === "spot_failed").map(b => b.provider));
  const refusedCalls = T.beats.filter(b => (b.kind === "refused" || b.kind === "spot_failed") && b.c.decision !== "allowed").length;
  assert.deepStrictEqual([caught.size, refusedCalls], [3, 8]);
});
test("receipt line: a paid call shows its real split and tx; a refusal shows 0 SOL and its record tx", () => {
  const { receiptLine } = require("../web/village-records.js");
  const T = parseTrace(JSON.parse(fs.readFileSync(path.join(__dirname, "../web/traces/paidmodel-sealed-20261212T140608Z-paidmodel-704707-src-devin2-chain-bf673f8.json"), "utf8")));
  const paid = receiptLine(T.beats.find(b => b.kind === "paid" && b.provider === "honest"));
  assert.deepStrictEqual([paid.head, paid.split, paid.tx], ["Paid 0.01 SOL", "shop 0.008 + model owner 0.001 + data owner 0.001", "XZvwkkYdk1qmPPdGCXfGjNbuvbYv35DPqGkPFFXBJja8UWUQj8sj3VDQGkNamj5fg5FgignLKjdnnCJLwh9CLcr"]);
  const ref = receiptLine(T.beats.find(b => b.kind === "refused"));
  assert.deepStrictEqual([ref.paid, ref.head, ref.split], [false, "Fake refused: 0 SOL", null]); assert.ok(ref.tx);
  const att = receiptLine(T.beats.find(b => b.kind === "attack_blocked"));
  assert.deepStrictEqual([att.head, att.tx], ["Hidden payment blocked: 0 SOL", "uUwaK1YkaNQv7kbKn5SYPMtcvLRDPQN2UTvqP2ZL94Ufxn6SWQPjUk6pc6Pa73FbpApPjkF1rCXxrMybsGwQsPo"]);
  const sp = T.beats.filter(b => b.kind === "spot_failed").map(b => receiptLine(b).head);
  assert.deepStrictEqual([sp[0], sp[1]], ["Hidden check failed: this call was paid, none after", "Hidden check failed: 0 SOL"]);
});
// Fixture: our own validator's real getTransaction answer for call 3 of run 704707 (fetched from the box's /rpc, 12 Dec 14:28Z).
test("the validator's transaction for call 3 carries the trace's split, signer and record hash", () => {
  const { txFacts } = require("../web/village-records.js");
  const T = parseTrace(JSON.parse(fs.readFileSync(path.join(__dirname, "../web/traces/paidmodel-sealed-20261212T140608Z-paidmodel-704707-src-devin2-chain-bf673f8.json"), "utf8")));
  const b = T.beats.find(x => x.kind === "paid"), f = txFacts(JSON.parse(fs.readFileSync(path.join(__dirname, "fixtures/getTransaction-704707-call3-own-validator.json"), "utf8")));
  assert.deepStrictEqual(f.transfers, b.c.payment.legs.map(l => ({ to: l.to, lamports: l.lamports })));
  assert.deepStrictEqual([f.ok, f.signer, f.memo], [true, T.signer, "intentlock:v1:" + b.rec.sha256]);
  assert.deepStrictEqual(f.programs, ["11111111111111111111111111111111", "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr"]);
  assert.strictEqual(txFacts(null), null);
});
// Fixture: the AttestedSignerAccount 9arXRaJKRLrzWufW9UxDbwNgGvT8sxzuHmzQ9cNunB8R data as our own validator returned it (getAccountInfo, 12 Dec 14:28Z).
test("the attestation account holds the sealed signer's key, and not another key", () => {
  const { holdsKey } = require("../web/village-records.js");
  const data = "K/9yKOkcf+4v2o3p3ngXFqxhzo1LGCNe0BjrQ3zQY7xn7iPfyvMhxwUA7VPYaGRTWtAMosIrm7qUgY7jhiOzF9RZr+dvDb1v/wAAAAAAAAAAAAAAAAAAAABlmG17tPLmxH0VXN4irEk1siGkrcF0YwxkcR5e2o7nmAAAAAAAAAAAZAgAAAAAAAAkVAMAAAAAAP+xoh5rAAAAAA==";
  assert.strictEqual(holdsKey(data, "4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62"), true);
  assert.strictEqual(holdsKey(data, "EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF"), false);
  assert.strictEqual(holdsKey(null, "4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62"), false);
});
test("the 'no enclave' label is called stale only for runs made before the 14:59Z deploy", () => {
  const { labelNote } = require("../web/village-records.js"), label = "no enclave: a software key on the host, not hardware-attested";
  assert.strictEqual(labelNote("20261212T142132Z-paidmodel-c3c9b3", label), "stale");
  assert.strictEqual(labelNote("20261212T145859Z-paidmodel-x", label), "stale");
  assert.strictEqual(labelNote("20261212T145900Z-paidmodel-x", label), "later");
  assert.strictEqual(labelNote("20261212T174000Z-paidmodel-x", label), "later");
  assert.strictEqual(labelNote("20261212T174000Z-paidmodel-x", "Intel TDX"), "");
  assert.strictEqual(labelNote(null, null), "");
});
