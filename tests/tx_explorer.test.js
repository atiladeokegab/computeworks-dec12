const test = require("node:test"), assert = require("node:assert"), fs = require("fs"), path = require("path");
const X = require("../web/tx-explorer.js");
const RUN = "20261212T140608Z-paidmodel-704707";
const R = X.parseRecords(fs.readFileSync(path.join(__dirname, "../records/" + RUN + ".jsonl"), "utf8"));
const EX = JSON.parse(fs.readFileSync(path.join(__dirname, "../evidence/" + RUN + "-transactions.json"), "utf8"));

test("records give one row per decision, each with its anchoring tx, and wallet labels", () => {
  assert.strictEqual(R.run, RUN);
  assert.strictEqual(R.rows.length, 15);
  assert.ok(R.rows.every(r => EX[r.tx] && EX[r.tx].transaction), "every record tx is in the committed export");
  assert.deepStrictEqual(R.rows.filter(r => r.decision === "allowed" && r.lamports).map(r => r.provider), ["honest", "honest", "honest", "sneaky"]);
  assert.deepStrictEqual(R.caught, ["sneaky"]);
  assert.strictEqual(R.labels.CQ5dkCNc6R15t9QskY8e52iBYXmQ761QKLJHeH4GRRb4, "shop: honest");
  assert.strictEqual(R.labels["7pdzzjQqSC9utmDviGTZTQ7iunEFWGwyCYBVCtEc5H7y"], "shop: sneaky (caught by hidden check)");
  assert.strictEqual(R.labels.EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF, "model owner: Qwen/Qwen3-1.7B");
  assert.match(R.labels.AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c, /^data owner: /);
  assert.ok(R.rows.find(r => r.provider === "sibling" && r.decision === "blocked"));
});

test("a paid call: three transfers, labelled balance changes, memo decoded to its decision", () => {
  const sig = R.rows.find(r => r.provider === "honest").tx, s = X.summarizeTx(EX[sig], R.labels, R.bySha);
  assert.strictEqual(s.ok, true); assert.strictEqual(s.fee, 5000); assert.strictEqual(s.feePayer, R.signer);
  assert.deepStrictEqual(s.signers.map(g => g.pubkey), [R.signer]);
  assert.deepStrictEqual(s.programs.map(p => p.name), ["System Program", "System Program", "System Program", "Memo Program"].filter((v, i, a) => a.indexOf(v) === i));
  const d = Object.fromEntries(s.changes.map(c => [c.label, c.delta]));
  assert.deepStrictEqual(d, { "IntentLock agent signer (fee payer)": -10005000, "shop: honest": 8000000, "model owner: Qwen/Qwen3-1.7B": 1000000, "data owner: Qwen3 pre-training corpus (undisclosed)": 1000000 });
  assert.strictEqual(s.memos.length, 1); assert.match(s.memos[0].meaning, /^Signed decision #3: pay_inference allowed \(honest\)$/);
  assert.match(s.blockTime, /^2026-12-12T\d\d:\d\d:\d\dZ$/);
});

test("a blocked call moves only the fee; the passport memo is recognised; bad input is rejected", () => {
  const sig = R.rows.find(r => r.provider === "sibling").tx, s = X.summarizeTx(EX[sig], R.labels, R.bySha);
  assert.deepStrictEqual(s.changes.map(c => [c.label, c.delta]), [["IntentLock agent signer (fee payer)", -5000]]);
  assert.match(s.memos[0].meaning, /blocked \(sibling\)$/);
  assert.strictEqual(s.refused, true);
  assert.strictEqual(X.summarizeTx(EX[R.rows.find(r => r.provider === "honest").tx], R.labels, R.bySha).refused, false);
  const pp = Object.keys(EX).find(k => EX[k].transaction && !R.rows.some(r => r.tx === k));
  assert.match(X.summarizeTx(EX[pp], R.labels, R.bySha).memos[0].meaning, /^Model passport registered/);
  assert.ok(!X.SIG.test("../../etc/passwd") && !X.RUN.test("../x") && X.SIG.test(sig));
  assert.strictEqual(X.signedSol(-10005000), "-0.010005 SOL");
});
