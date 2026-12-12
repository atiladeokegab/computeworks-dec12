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
  const api = { parseRecords };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.VillageRecords = api;
})(typeof window !== "undefined" ? window : globalThis);
