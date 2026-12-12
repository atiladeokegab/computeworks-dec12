const test = require("node:test"), assert = require("node:assert"), fs = require("node:fs"), path = require("node:path");
const { parseRecords } = require("../web/village-records.js");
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
