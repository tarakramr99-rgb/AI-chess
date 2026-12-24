'use strict';
window.PHONE = true;
/* Connects the page to the engine in this device, instead of to a program on a computer. */
const Phone = (() => {
  const engine = new Worker('./engine.js', { type: 'module' }), waiting = {}, box = document.createElement('iframe');
  let n = 0;
  box.setAttribute('sandbox', 'allow-scripts'); box.src = './runner.html'; box.hidden = true; box.title = 'Locked page for programs';
  const get = async (f, how) => { const r = await fetch(f); if (!r.ok) throw Error('Missing file: ' + f); return r[how](); };
  const kit = Promise.all([get('./runner.js', 'text'), get('./py/pyodide.mjs', 'text'), get('./py/pyodide.asm.mjs', 'text'), get('./py/pyodide.asm.wasm', 'arrayBuffer'), get('./py/python_stdlib.zip', 'arrayBuffer'), get('./py/pyodide-lock.json', 'text')]);
  const locked = new Promise((ok, no) => { box.onload = async () => { try { const [worker, main, asm, wasm, stdlib, lock] = await kit; box.contentWindow.postMessage({ kit: { worker, main, asm, files: { wasm, stdlib, lock } } }, '*'); ok(); } catch (e) { no(e); } }; });
  document.body.append(box);
  addEventListener('message', (e) => { if (e.source === box.contentWindow && e.data.ran) engine.postMessage(e.data); });
  engine.onmessage = async ({ data }) => {
    if (data.run) { await locked; return box.contentWindow.postMessage({ run: data.run }, '*'); }
    if (data.view) { if (sentAt == visit) show(data.view); return; } // White is at work: show what is known so far
    if (data.trouble) return fail(data.trouble);
    const w = waiting[data.id]; delete waiting[data.id];
    if (data.error) w.no(Error(data.error)); else w.ok(data.ok);
  };
  engine.onerror = (e) => fail('The game could not start on this device. Update your browser or Android System WebView. ' + (e.message || ''));
  if ('serviceWorker' in navigator && location.protocol == 'https:' && !location.hostname.endsWith('.invalid')) navigator.serviceWorker.register('./sw.js').catch(() => {});
  navigator.storage?.persist?.();
  async function text(a) { // links to texts open here, with a copy button
    const t = await call(a.getAttribute('href')), d = document.createElement('dialog');
    d.className = 'text'; d.innerHTML = `<div class="row"><button class="go">Copy</button><button>Close</button></div><pre class="cmd">${esc(t)}</pre>`;
    const [copy, close] = d.querySelectorAll('button');
    copy.onclick = async () => { try { await navigator.clipboard.writeText(t); copy.textContent = 'Copied'; } catch { getSelection().selectAllChildren(d.querySelector('pre')); } };
    close.onclick = () => d.close(); d.onclose = () => d.remove(); document.body.append(d); d.showModal();
  }
  document.addEventListener('click', (e) => { const a = e.target.closest('a[href^="/api/"]'); if (a) { e.preventDefault(); text(a).catch(fail); } });
  const call = (path, body) => new Promise((ok, no) => { waiting[++n] = { ok, no }; engine.postMessage({ id: n, path, body }); });
  return call;
})();
