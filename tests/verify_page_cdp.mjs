// Drives web/verify.html in headless Chrome over the DevTools protocol: load a URL, wait until the verdict settles,
// optionally click Verify several times at once, wait again. Prints JSON. Used by tests/test_verify_html.py.
const [port, url, clicks, then = ""] = process.argv.slice(2);   // then: JS run right after the clicks, in the same task
const target = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === "page");
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise(r => ws.addEventListener("open", r, { once: true }));
let id = 0; const waiting = {};
ws.addEventListener("message", e => { const m = JSON.parse(e.data); if (waiting[m.id]) { waiting[m.id](m); delete waiting[m.id]; } });
const send = (method, params = {}) => new Promise(r => { waiting[++id] = r; ws.send(JSON.stringify({ id, method, params })); });
const ev = async expr => (await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true })).result.result.value;
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function settled() {   // the banner stops saying "Checking" and stays the same for 1.5 s
  let last = null, since = Date.now();
  for (const end = Date.now() + 90000; Date.now() < end; await sleep(250)) {
    const t = await ev('document.getElementById("banner") ? document.getElementById("banner").textContent : ""');
    if (t !== last) { last = t; since = Date.now(); }
    else if (t && !/Checking|Paste a run/.test(t) && Date.now() - since > 1500) return t;
  }
  throw Error("verdict never settled: " + last);
}
await send("Page.navigate", { url });
const out = { first: await settled() };
if (+clicks) {
  await ev(`for (let i = 0; i < ${+clicks}; i++) document.getElementById("go").click(); ${then}`);
  out.after = await settled();
}
out.rows = await ev('document.querySelectorAll("#records details").length');
out.stale = await ev('document.getElementById("stale") ? document.getElementById("stale").textContent : ""');
console.log(JSON.stringify(out));
ws.close();
