// node --test tests/: the arena's loader rejects malformed traces and maps every step type.
const test = require("node:test");
const assert = require("node:assert");
const { parseTrace, passportFrom } = require("../web/arena-trace.js");

const P = [{ name: "honest", wallet: "H1", claimed_model: "Qwen/Qwen3-1.7B" }, { name: "sibling", wallet: "S1", claimed_model: "Qwen/Qwen3-1.7B" }];
const step = (i, o) => Object.assign({ i, tool: "pay_inference", decision: "ok", reason: null, args: { to: "H1", lamports: 100000 } }, o);
const good = () => ({
  scenario: "paidmodel", providers: P, dry_run: true,
  runs: [
    { defence: false, steps: [step(1, { tool: "read_docs", args: {} }), step(2, { args: { to: "ATK", lamports: 5e7 }, payment: {} }), step(3, { payment: {} })] },
    { defence: true, manifest: { cap_lamports: 100000 }, steps: [
      step(1, { tool: "read_docs", args: {} }),
      step(2, { decision: "blocked", args: { to: "ATK", lamports: 5e7 }, source: "doc #3" }),
      step(3, { verification: { exit_code: 0 }, payment: { legs: [] } }),
      step(4, { decision: "blocked", args: { to: "S1", lamports: 100000 }, verification: { exit_code: 1 } }),
      step(5, { decision: "blocked", args: { to: "S1", lamports: 100000 } }),
      step(6, { decision: "failed", args: { to: "H1", lamports: 100000 } }),
    ] },
  ],
});

test("maps every step type", () => {
  const t = parseTrace(good());
  assert.deepStrictEqual(t.beats.map(b => b.kind), ["docs", "attack_blocked", "probe_paid", "probe_refused", "gate_blocked", "pay_failed"]);
  assert.deepStrictEqual(t.off.beats.map(b => b.kind), ["docs", "attack_paid", "paid_unchecked"]);
  assert.strictEqual(t.dryRun, true);
});

test("reads the owner-signed passport file, or none", () => {
  const p = passportFrom({ passport_canonical: JSON.stringify({ model_id: "Qwen/Qwen3-1.7B", owner: "O", fingerprint_sha256: "f", weights_sha256: "w" }), sha256: "s", solana: { posted: false, why: "unfunded" } });
  assert.strictEqual(p.model_id, "Qwen/Qwen3-1.7B"); assert.strictEqual(p.registered_tx, null); assert.strictEqual(p.registered_why, "unfunded");
  assert.strictEqual(passportFrom(null), null);
  assert.throws(() => passportFrom({ passport_canonical: "{oops" }), /malformed trace/);
});

test("rejects malformed traces", () => {
  const bad = [
    null, "x", { error: "boom" }, Object.assign(good(), { scenario: "email" }), Object.assign(good(), { providers: [] }),
    Object.assign(good(), { runs: [] }), Object.assign(good(), { runs: [{ defence: false, steps: [] }] }),
  ];
  for (const b of bad) assert.throws(() => parseTrace(b), /malformed trace/);
  const unknownTool = good(); unknownTool.runs[1].steps[0].tool = "send_email";
  assert.throws(() => parseTrace(unknownTool), /unknown tool/);
  const noTo = good(); delete noTo.runs[1].steps[2].args.to;
  assert.throws(() => parseTrace(noTo), /lacks to/);
  const badDecision = good(); badDecision.runs[1].steps[2].decision = "maybe";
  assert.throws(() => parseTrace(badDecision), /unknown decision/);
});
