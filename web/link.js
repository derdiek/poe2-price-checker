/* Verbindung zum Windows-Programm, zum Beispiel bei GeForce Now: Ist ein Code eingetragen, geht jedes eingefügte Item
   zusätzlich an das LootScale mit demselben Code. Ohne Code wird nichts verschickt. */
(() => {
'use strict';
const $ = id => document.getElementById(id), EN = document.documentElement.lang === 'en', BOX = document.currentScript.dataset.dir + 'box.php';
const T = EN ? {
  wait: 'Connecting …', on: '✓ connected', gone: 'not connected', net0: 'no server', off: 'No program with this code is online. Is LootScale running with “GeForce Now” turned on?',
  net: 'No connection to the server. Please try again in a moment.', sent: '✓ Sent to your program: ', lost: 'Not sent to your program: '
} : {
  wait: 'Verbinde …', on: '✓ verbunden', gone: 'nicht verbunden', net0: 'kein Server', off: 'Kein Programm mit diesem Code erreichbar. Läuft LootScale und ist dort „GeForce Now“ eingeschaltet?',
  net: 'Keine Verbindung zum Server. Versuch es gleich noch einmal.', sent: '✓ An dein Programm geschickt: ', lost: 'Nicht an dein Programm geschickt: '
};
const KEY = 'lootscale-link', ITEM = /^\s*(Item Class|Gegenstandsklasse): /;
const clean = s => s.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 8), show = s => s.length > 4 ? s.slice(0, 4) + '-' + s.slice(4) : s;
const say = (id, text, good) => { $(id).textContent = text; $(id).className = good ? 'good' : 'bad'; $(id).hidden = !text; };
let code = '', asked = 0, on = null, last = 0;
async function ask(data) {
  const r = await fetch(BOX, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({code, ...data}), credentials: 'omit'});
  return r.json();
}
function state(now) { on = now; last = Date.now(); say('linkState', on === null ? T.net0 : on ? T.on : T.gone, on); $('linkState').title = on === null ? T.net : on ? '' : T.off; }
async function check() {
  const n = ++asked;
  if (code.length < 8) return;
  if ($('linkState').hidden) say('linkState', T.wait, true);
  let now = null;
  try { now = (await ask({})).ok; } catch { /* kein Netz */ }
  if (n === asked) state(now);
}
async function send() {
  const text = $('text').value.trim();
  if (code.length < 8 || !ITEM.test(text)) return;
  let r = {};
  try { r = await ask({text}); } catch { /* kein Netz */ }
  asked++;                                          // eine ältere Nachfrage überschreibt das nicht mehr
  state('ok' in r ? r.ok : null);
  if (r.ok) {
    say('linkSent', T.sent + text.split(/\r?\n-{8}/)[0].split(/\r?\n/).slice(2).join(', '), true);
    if (document.activeElement === $('text')) $('text').select();      // das nächste Strg+V ersetzt den Text
  } else say('linkSent', T.lost + (r.error === 'offline' ? T.off : T.net));
}
function setCode(v) {
  code = clean(v); $('code').value = show(code); $('linkState').hidden = $('linkSent').hidden = true; asked++;
  try { if (code.length === 8) localStorage.setItem(KEY, code); else if (!code) localStorage.removeItem(KEY); } catch { /* gesperrt */ }
  check();
}
$('code').addEventListener('input', e => { if (e.inputType !== 'deleteContentBackward' || clean(e.target.value).length !== 4) setCode(e.target.value); });
$('text').addEventListener('input', send);
const fromLink = () => { if (/^#[A-Za-z0-9-]{8,9}$/.test(location.hash)) setCode(location.hash.slice(1)); };
addEventListener('hashchange', fromLink);
try { const old = localStorage.getItem(KEY); if (old) setCode(old); } catch { /* gesperrt */ }
fromLink();
setInterval(() => { if (!document.hidden && Date.now() - last > (on ? 9000 : 2500)) check(); }, 3000);      // getrennt: schneller nachsehen
})();
