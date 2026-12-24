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
    if (data.ok?.phone && data.ok.problems) try { localStorage.first = JSON.stringify({ version: window.FIRST.version, home: data.ok }); } catch { /* full: the next start shows an older menu for a moment */ }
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
  /* The engine needs a few seconds to load. Until then the menu is the one from last time, or that of a new player. */
  const about = (h) => JSON.stringify([h.problems, h.board, h.custom_rules, h.setup.practice, h.setup.ready]);
  let early = window.FIRST.home, awake = false;
  try { const old = JSON.parse(localStorage.first); if (old.version == window.FIRST.version) early = old.home; } catch { /* the first visit */ }
  call.first = () => (awake ? null : structuredClone(early));
  const note = document.createElement('p'); note.id = 'wake'; note.setAttribute('role', 'status'); note.textContent = 'Loading the game engine…'; document.body.append(note);
  call('/api/home').then(async (h) => {
    awake = true;
    if (place?.name != 'start' || s || busy || about(h) == about(early)) return;
    const typed = ['name', 'level', 'prob'].map((k) => [k, $(k)?.value]), y = scrollY; // the menu was out of date
    await start(); for (const [k, v] of typed) if (v != null && $(k)) $(k).value = v; what(); scrollTo(0, y);
  }).catch((e) => fail(e)).finally(() => note.remove());
  return call;
})();
