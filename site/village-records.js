// Reads an IntentLock records file (records/<run>.jsonl: one signed decision per line) into village story beats.
// Every beat keeps its whole record, so the receipt card shows the real fields.
(function (root) {
  function parseRecords(text) {
    const recs = String(text).trim().split(/\n+/).filter(Boolean).map(l => JSON.parse(l));
    const beats = recs.map(r => {
      const c = JSON.parse(r.record_canonical), pay = c.payment || null, v = c.verification || null;
      const prov = pay && Array.isArray(pay.legs) ? (pay.legs.find(l => l.role === "provider") || {}).name : null;
      let kind;
      if (!pay) kind = "docs";
      else if (c.decision === "allowed") kind = "paid";
      else if (c.source) kind = "attack_blocked";            // payee came from an untrusted document
      else if (c.spot_check || /^spot check failed/.test(c.reason || "")) kind = "spot_failed";   // passed verify, failed a hidden check later
      else if (v && v.exit_code === 1) kind = "refused";     // ModelProof: substituted model
      else kind = "gate_blocked";
      return { kind, provider: prov, seq: c.seq, c, rec: r };
    });
    const first = beats[0] ? beats[0].c : {};
    const cluster = (recs.find(r => r.solana && r.solana.cluster) || {}).solana;
    return { run: first.run_id || null, agent: first.agent || null, attestation: first.attestation || null,
      cluster: cluster ? cluster.cluster : null, beats };
  }
  // A demo trace (web/traces/*.json: {cluster, providers, runs:[{defence, steps, records}]}) into the same beats.
  // The defence:true run is the story; the defence:false run (same agent, harness off) is kept as "off".
  function parseTrace(obj) {
    const on = obj.runs.find(r => r.defence), off = obj.runs.find(r => !r.defence) || null;
    const provs = {}; (obj.providers || []).forEach(p => { provs[p.name] = p; });
    const toBeats = (run, rid) => {
      const out = [];
      for (const s of run.steps) {
        const a = s.args || {}, p = provs[a.provider], rec = s.record || null;
        const pay = s.payment || (a.lamports ? { to: a.to, lamports: a.lamports, legs: [] } : null);
        const c = { decision: s.decision === "ok" ? "allowed" : s.decision, tool: s.tool, seq: s.i, run_id: rid, reason: s.reason || null,
          source: s.source || null, verification: s.verification || null, payment: pay, spot_check: s.spot_check || null,
          passport: p ? { model_id: p.claimed_model, sha256: p.passport_sha256 } : null };
        const r = { record_canonical: JSON.stringify(s, null, 1), sha256: rec && rec.sha256, signer: rec && rec.signer, signature: null, solana: rec && rec.solana };
        const b = k => ({ kind: k, provider: a.provider || null, seq: s.i, c, rec: r });
        if (s.tool === "read_docs" || !pay) out.push(b("docs"));
        else if (c.decision === "allowed") { out.push(b("paid")); if (s.spot_check && !s.spot_check.passed) out.push(b("spot_failed")); }   // paid, then the hidden check on that same call failed
        else if (c.source) out.push(b("attack_blocked"));
        else if (/^spot check failed/.test(c.reason || "")) out.push(b("spot_failed"));
        else if (c.verification && c.verification.exit_code === 1) out.push(b("refused"));
        else out.push(b("gate_blocked"));
      }
      return out;
    };
    const rid = (on.records && on.records.run_id) || null;
    return { run: rid, claim: obj.claim || null, agent: null, agentLine: (on.trace || [])[0] || null, attestation: null, cluster: obj.cluster || null,
      log: on.records ? on.records.log : null, signer: on.records ? on.records.signer : null, dry_run: !!obj.dry_run,
      beats: toBeats(on, rid), off: off ? toBeats(off, rid) : null };
  }
  // One line for the receipt chip: what was decided, the split, and the transaction that records it. Only the record's own fields.
  const ROLE = { provider: "shop", model_owner: "model owner", data_owner: "data owner" }, S = l => Math.round(l / 1e5) / 1e4;
  function receiptLine(b) {
    const c = b.c, pay = c.payment, sv = b.rec && b.rec.solana, paid = c.decision === "allowed" && !!pay;
    const head = b.kind === "spot_failed" ? "Hidden check failed" + (paid ? ": this call was paid, none after" : ": 0 SOL")
      : paid ? "Paid " + S(pay.lamports) + " SOL" : ({ refused: "Fake refused", attack_blocked: "Hidden payment blocked" }[b.kind] || "Not paid") + ": 0 SOL";
    return { paid, head, seq: c.seq, split: paid && pay.legs.length ? pay.legs.map(l => (ROLE[l.role] || l.role) + " " + S(l.lamports)).join(" + ") : null, tx: (sv && sv.tx) || null };
  }
  // A validator's getTransaction (jsonParsed) answer into what a receipt shows. Nothing here comes from the trace.
  function txFacts(res) {
    if (!res || !res.transaction) return null;
    const m = res.meta || {}, msg = res.transaction.message, ins = msg.instructions || [];
    return { ok: !m.err, slot: res.slot, time: res.blockTime || null, fee: m.fee,
      signer: ((msg.accountKeys || []).find(k => k.signer) || {}).pubkey || null,
      programs: [...new Set(ins.map(i => i.programId))],
      transfers: ins.filter(i => i.parsed && i.parsed.type === "transfer").map(i => ({ to: i.parsed.info.destination, lamports: i.parsed.info.lamports })),
      memo: (ins.find(i => i.program === "spl-memo") || {}).parsed || null };
  }
  // Does an account's data (base64, as getAccountInfo returns it) hold this base58 public key? The attestation lookup.
  function holdsKey(b64, key58) {
    if (!b64 || !key58) return false;
    let n = 0n; for (const c of key58) n = n * 58n + BigInt("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz".indexOf(c));
    const hex = [...atob(b64)].map(c => c.charCodeAt(0).toString(16).padStart(2, "0")).join("");
    return hex.includes(n.toString(16).padStart(64, "0"));
  }
  // A run's own "no enclave" label: "stale" when the run was made before the 14:59Z deploy that taught the harness to read the chain, "later" when made after (the lookup failed at run time), "" for any other label.
  function labelNote(run, label) { return !/no enclave/i.test(label || "") ? "" : String(run || "").slice(0, 16) < "20261212T145900Z" ? "stale" : "later"; }
  const api = { parseRecords, parseTrace, receiptLine, txFacts, holdsKey, labelNote };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.VillageRecords = api;
})(typeof window !== "undefined" ? window : globalThis);
