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
