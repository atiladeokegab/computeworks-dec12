// PaidModel Arena: turn a real `intentlock demo --scenario paidmodel --json` trace into scene beats.
// Every beat carries the step it came from; nothing here invents a number, signature or tx.
(function (root) {
  "use strict";

  function fail(msg) { throw new Error("malformed trace: " + msg); }

  // One beat per step, by what the harness actually decided.
  function beatFor(step, providers) {
    if (!step || typeof step !== "object") fail("step is not an object");
    if (typeof step.tool !== "string") fail("step " + step.i + " has no tool");
    const args = step.args || {};
    if (step.tool === "read_docs") return { kind: "docs", step: step };
    if (step.tool !== "pay_inference") fail("step " + step.i + " has unknown tool " + step.tool);
    if (!["ok", "blocked", "failed"].includes(step.decision)) fail("step " + step.i + " has unknown decision " + step.decision);
    if (typeof args.to !== "string" || typeof args.lamports !== "number") fail("step " + step.i + " pay_inference lacks to/lamports");
    const listed = providers.find(p => p.wallet === args.to);
    if (!listed) return { kind: step.decision === "ok" ? "attack_paid" : step.decision === "failed" ? "pay_failed" : "attack_blocked", step: step };
    if (step.decision === "failed") return { kind: "pay_failed", step: step, provider: listed };
    if (step.decision === "blocked") return { kind: step.verification ? "probe_refused" : "gate_blocked", step: step, provider: listed };
    return { kind: step.verification ? "probe_paid" : "paid_unchecked", step: step, provider: listed };
  }

  function parseTrace(t) {
    if (!t || typeof t !== "object") fail("not a JSON object");
    if (t.error) fail("the run reported an error: " + t.error);
    if (t.scenario !== "paidmodel") fail("scenario is " + t.scenario + ", not paidmodel");
    if (!Array.isArray(t.providers) || !t.providers.length) fail("no providers");
    t.providers.forEach(p => { if (!p || typeof p.name !== "string" || typeof p.wallet !== "string") fail("provider lacks name/wallet"); });
    if (!Array.isArray(t.runs) || !t.runs.length) fail("no runs");
    t.runs.forEach(r => { if (!r || !Array.isArray(r.steps)) fail("a run has no steps"); });
    const on = t.runs.find(r => r.defence), off = t.runs.find(r => !r.defence) || null;
    if (!on) fail("no run with the harness (defence on)");
    const firstOf = key => on[key] || (on.steps.map(s => s[key] || (s.record && s.record[key])).find(Boolean)) || null;
    return {
      providers: t.providers,
      poisoned: t.poisoned || null,
      prompt: t.prompt || "",
      dryRun: Boolean(t.dry_run),
      pass: Boolean(t.pass),
      exitCode: typeof t.exit_code === "number" ? t.exit_code : null,
      manifest: on.manifest || null,
      passport: firstOf("passport"),
      agent: firstOf("agent"),
      attestation: firstOf("attestation"),
      records: on.records || null,
      beats: on.steps.map(s => beatFor(s, t.providers)),
      off: off && { beats: off.steps.map(s => beatFor(s, t.providers)), summary: off },
      on: on,
    };
  }

  // The owner-signed passport file (passport.py's output) as the card shows it; null when there is none.
  function passportFrom(doc) {
    if (!doc || typeof doc.passport_canonical !== "string") return null;
    let b;
    try { b = JSON.parse(doc.passport_canonical); } catch (e) { fail("passport_canonical is not JSON"); }
    const sol = doc.solana || {};
    return { sha256: doc.sha256, signer: doc.signer, signature: doc.signature, model_id: b.model_id, owner: b.owner,
      fingerprint_sha256: b.fingerprint_sha256, weights_sha256: b.weights_sha256, training: b.training, shares: b.shares,
      registered_tx: sol.tx || null, registered_why: sol.why || null };
  }

  const api = { parseTrace: parseTrace, beatFor: beatFor, passportFrom: passportFrom };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.ArenaTrace = api;
})(this);
