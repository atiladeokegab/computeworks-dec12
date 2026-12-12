/* Parsing for tx.html, the run's own-validator explorer. No DOM here: node --test runs it (tests/tx_explorer.test.js). */
(function (root, factory) { const m = factory(); if (typeof module === "object" && module.exports) module.exports = m; else root.TxExplorer = m; })(this, function () {
  const PROGRAMS = {
    "11111111111111111111111111111111": "System Program",
    "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr": "Memo Program",
    "ComputeBudget111111111111111111111111111111": "Compute Budget Program",
    "JfLiYaRD5cAuuXkhwqfRi65BkYvMCnsEkPUY25KESvi": "IntentLock attest program",
  };
  const SIG = /^[1-9A-HJ-NP-Za-km-z]{64,90}$/, RUN = /^[A-Za-z0-9._-]{1,80}$/;
  const ROLE = { provider: "shop", model_owner: "model owner", data_owner: "data owner" };

  // records/<run>.jsonl -> one row per signed decision, plus labels for every wallet the records name
  function parseRecords(text) {
    const rows = [], labels = {}, bySha = {}, caught = new Set();
    let run = "", signer = "", attestation = null, passport = null;
    for (const line of String(text).split("\n")) {
      if (!line.trim()) continue;
      const rec = JSON.parse(line), c = JSON.parse(rec.record_canonical);
      run = run || c.run_id; signer = signer || rec.signer;
      attestation = attestation || c.attestation || null; passport = passport || c.passport || null;
      const pay = c.payment || null, sc = c.spot_check || null;
      const m = /provider (\S+)/.exec(c.reason || "");
      const provider = (pay && (pay.legs || []).find(l => l.role === "provider") || {}).name || (sc && sc.provider) || (m && m[1]) || "";
      if (sc && sc.passed === false) caught.add(sc.provider);
      for (const l of (pay && pay.legs) || []) if (!labels[l.to]) labels[l.to] = { role: l.role, name: l.name };
      const row = { seq: c.seq, tool: c.tool, decision: c.decision, reason: c.reason || "", provider, lamports: pay && c.decision === "allowed" ? pay.lamports : 0,
        sha256: rec.sha256, tx: (rec.solana && rec.solana.tx) || null, spot_failed: !!(sc && sc.passed === false) };
      rows.push(row); bySha[rec.sha256] = row;
    }
    if (signer) labels[signer] = { role: "agent", name: "IntentLock agent signer (fee payer)" };
    if (attestation && attestation.attested_signer_pda) labels[attestation.attested_signer_pda] = { role: "attest", name: "AttestedSignerAccount (TDX-enrolled key)" };
    const label = {};
    for (const [k, v] of Object.entries(labels))
      label[k] = v.role === "provider" ? "shop: " + v.name + (caught.has(v.name) ? " (caught by hidden check)" : "")
        : v.role === "agent" || v.role === "attest" ? v.name : (ROLE[v.role] || v.role) + ": " + v.name;
    return { run, signer, attestation, passport, rows, bySha, labels: label, caught: [...caught] };
  }

  function memoMeaning(memo, bySha) {
    let m = /^intentlock:v1:([0-9a-f]{64})$/.exec(memo);
    if (m) { const r = bySha && bySha[m[1]]; return r ? "Signed decision #" + r.seq + ": " + r.tool + " " + r.decision + (r.provider ? " (" + r.provider + ")" : "") : "Signed decision record " + m[1].slice(0, 12) + "..."; }
    m = /^paidmodel:passport:v1:([0-9a-f]{64})$/.exec(memo);
    if (m) return "Model passport registered (sha256 " + m[1].slice(0, 12) + "...)";
    return "";
  }

  // a getTransaction(jsonParsed) result -> what the page shows
  function summarizeTx(tx, labels, bySha) {
    labels = labels || {};
    const msg = tx.transaction.message, meta = tx.meta || {};
    const keys = msg.accountKeys.map(k => typeof k === "string" ? { pubkey: k, signer: false, writable: false } : k);
    const ixs = [...msg.instructions, ...((meta.innerInstructions || []).flatMap(x => x.instructions))];
    const programs = [...new Set(ixs.map(i => i.programId || (keys[i.programIdIndex] || {}).pubkey))].map(id => ({ id, name: PROGRAMS[id] || "" }));
    const memos = ixs.filter(i => i.program === "spl-memo" && typeof i.parsed === "string").map(i => i.parsed);
    if (!memos.length) for (const l of meta.logMessages || []) { const m = /^Program log: Memo \(len \d+\): "(.*)"$/.exec(l); if (m) memos.push(m[1]); }
    const name = pk => labels[pk] || PROGRAMS[pk] || "";
    const changes = keys.map((k, i) => ({ pubkey: k.pubkey, label: name(k.pubkey), pre: (meta.preBalances || [])[i], post: (meta.postBalances || [])[i] }))
      .map(c => Object.assign(c, { delta: c.post - c.pre })).filter(c => c.delta);
    const transfers = ixs.filter(i => i.program === "system" && i.parsed && i.parsed.type === "transfer")
      .map(i => ({ from: i.parsed.info.source, to: i.parsed.info.destination, lamports: i.parsed.info.lamports, toLabel: name(i.parsed.info.destination) }));
    return {
      slot: tx.slot, blockTime: tx.blockTime ? new Date(tx.blockTime * 1000).toISOString().replace(".000Z", "Z") : null,
      ok: meta.err == null, err: meta.err == null ? null : JSON.stringify(meta.err), fee: meta.fee,
      feePayer: keys[0] && keys[0].pubkey, signers: keys.filter(k => k.signer).map(k => ({ pubkey: k.pubkey, label: name(k.pubkey) })),
      signatures: tx.transaction.signatures || [], programs, changes, transfers,
      memos: memos.map(text => ({ text, meaning: memoMeaning(text, bySha) })),
      // a blocked decision's record still lands on chain: memo only, no transfer
      refused: !transfers.length && memos.some(t => { const m = /^intentlock:v1:([0-9a-f]{64})$/.exec(t), r = m && bySha && bySha[m[1]]; return !!r && r.decision === "blocked"; }),
    };
  }

  const sol = l => (l / 1e9).toFixed(9).replace(/0+$/, "").replace(/\.$/, "") + " SOL";
  const signedSol = l => (l > 0 ? "+" : l < 0 ? "-" : "") + sol(Math.abs(l));
  return { PROGRAMS, SIG, RUN, parseRecords, summarizeTx, memoMeaning, sol, signedSol };
});
