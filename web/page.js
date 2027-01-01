/* Oberfläche der Webversion. Es gibt keine Anfragen an die Trade-Seite, nur der Link führt dorthin. */
(() => {
'use strict';
const A = window.PoE2Item, $ = id => document.getElementById(id), EN = document.documentElement.lang === 'en';
const DIR = document.currentScript.dataset.dir;
const T = EN ? {
  min: 'Min', max: 'Max', must: 'Required', tier: 'Tier', range: 'possible', of: 'of {n} ticked modifiers must match', all: 'all', some: 'at least {a}',
  loose: 'Looser: at least {a} of {n}', near: 'Similar {w}: {a} to {b}', nearUp: 'Similar {w}: up to {b}', nearMods: ', at least {a} of {n}', only: 'The one ticked modifier must match.', none: 'No modifier ticked: the search only uses the item type.', prop: 'always counts',
  noitem: 'This is not a Path of Exile 2 item. Hover the item in the game, press Ctrl+C and paste the text here. The game must be set to English or German.',
  noname: 'The copied text has no item name. Please copy the item again.', load: 'The item data could not be loaded. Please reload the page.',
  big: 'This search is probably too large for visitors who are not logged in on the trade site. Untick some modifiers or log in there.',
  cut: 'The item has more values than the trade site allows without a login. The most important ones are ticked.',
  unknown: 'Not recognized, so not part of the search: ', unid: 'This item is unidentified, so its modifiers are unknown.', copied: 'Copied', copy: 'Copy link',
  corrupted: 'corrupted', ilvl: 'item level', fail: 'Copying did not work. Right-click the red button and copy the link there.'
} : {
  min: 'Min', max: 'Max', must: 'Pflicht', tier: 'Tier', range: 'möglich', of: 'von {n} angehakten Modifiern müssen passen', all: 'alle', some: 'mindestens {a}',
  loose: 'Lockerer: mindestens {a} von {n}', near: 'Ähnliche Werte: {w} {a} bis {b}', nearUp: 'Ähnliche Werte: {w} bis {b}', nearMods: ', mindestens {a} von {n}', only: 'Der eine angehakte Modifier muss passen.', none: 'Kein Modifier angehakt: gesucht wird nur nach der Art des Items.', prop: 'zählt immer',
  noitem: 'Das ist kein Item aus Path of Exile 2. Zeig im Spiel auf das Item, drück Strg+C und füg den Text hier ein. Das Spiel muss auf Deutsch oder Englisch laufen.',
  noname: 'Im kopierten Text fehlt der Name des Items. Bitte kopier es noch einmal.', load: 'Die Item-Daten konnten nicht geladen werden. Bitte lade die Seite neu.',
  big: 'Diese Suche ist wahrscheinlich zu groß, wenn du auf der Trade-Seite nicht angemeldet bist. Nimm ein paar Haken weg oder melde dich dort an.',
  cut: 'Das Item hat mehr Werte, als die Trade-Seite ohne Anmeldung erlaubt. Angehakt sind die wichtigsten.',
  unknown: 'Nicht erkannt und deshalb nicht in der Suche: ', unid: 'Das Item ist nicht identifiziert, seine Modifier sind deshalb unbekannt.', copied: 'Kopiert', copy: 'Link kopieren',
  corrupted: 'verderbt', ilvl: 'Gegenstandsstufe', fail: 'Kopieren hat nicht geklappt. Klick mit rechts auf den roten Knopf und kopier dort den Link.'
};
const NAMES = {'DPS gesamt': 'Total DPS', 'Physische DPS': 'Physical DPS', 'Elementare DPS': 'Elemental DPS', 'Rüstung': 'Armour', 'Ausweichen': 'Evasion',
  'Energieschild': 'Energy Shield', 'Blockchance': 'Block chance', 'Summe Elementarwiderstände': 'Total elemental resistance',
  'in DPS enthalten': 'included in DPS', 'in Abwehrwert enthalten': 'included in the defence value', 'in Spirit enthalten': 'included in Spirit',
  'in Summe Ele-Res enthalten': 'included in total elemental resistance', 'fester Wert': 'fixed value', 'Salbung, austauschbar': 'anointment, replaceable',
  'Rune, austauschbar': 'rune, replaceable', 'Skill der Basis': 'skill of the base', 'Basiswert': 'base value'};
const say = s => EN && NAMES[s] || s, fill = (s, o) => s.replace(/\{(\w)\}/g, (_, k) => o[k]);
const el = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
let item = null, rows = [], need = 0, run = 0;

const get = f => fetch(DIR + f, {cache: 'no-cache'}).then(r => { if (!r.ok) throw new Error(f); return r.json(); });
const ready = get('data.json').then(d => {
  const old = store(), list = $('league');
  list.replaceChildren(...d.leagues.map(l => el('option', {value: l, textContent: l})));
  if (d.leagues.includes(old.league)) list.value = old.league;
  for (const k of ['discount', 'status']) if ([...$(k).options].some(o => o.value === old[k])) $(k).value = old[k];
  return new A.Parser(d);
});
ready.catch(() => message(T.load));
let german = null;

function store(data) {
  try { if (data) localStorage.setItem('poe2web', JSON.stringify(data)); return JSON.parse(localStorage.getItem('poe2web')) || {}; } catch { return {}; }
}
function message(...texts) {
  $('msg').hidden = !texts.length;
  $('msg').replaceChildren(...texts.map(t => el('div', {textContent: t})));
}

async function read() {
  const text = $('text').value, mine = ++run;
  if (!text.trim()) { item = null; $('result').hidden = true; $('text').classList.remove('small'); message(); return; }
  try {
    const parser = await ready;
    if (A.isGerman(text) && !parser.german) parser.german = new A.German(await (german = german || get('de.json')));
    if (mine !== run) return;
    item = parser.parse(text);
  } catch (e) {
    if (mine !== run) return;
    item = null; $('result').hidden = true;
    german = A.isGerman(text) && !(e instanceof A.ParseError) ? null : german;
    message(e instanceof A.ParseError ? T[e.message] : T.load);
    return;
  }
  $('text').classList.add('small');
  start();
}

/* Vorauswahl neu setzen: nach dem Einfügen und wenn Abschlag oder Basis geändert wird */
function start() {
  if (!item) return;
  const byBase = $('base').checked, p = A.preset(item, byBase), d = Number($('discount').value) / 100;
  rows = item.mods.map(m => {
    const b = A.bound(m, d);
    return {m, on: p.use.includes(m), min: m.lower ? null : b, max: m.lower ? b : null, must: m.key};
  });
  need = free().length;                             // jeder angehakte Mindestwert gilt, lockerer geht es über den zweiten Knopf
  const notes = [];
  if (p.cut) notes.push(T.cut);
  if (item.unidentified) notes.push(T.unid);
  if (item.unknown.length) notes.push(T.unknown + item.unknown.join('; '));
  message(...notes);
  const unique = item.rarity === 'Unique', title = !EN && item.shownName || item.name || item.base, base = !EN && item.shownBase || item.base;
  $('name').textContent = title;
  $('info').textContent = [base !== title && base, item.ilvl && `${T.ilvl} ${item.ilvl}`, item.corrupted && T.corrupted].filter(Boolean).join(' · ');
  $('baseBox').hidden = unique || !item.category || item.rarity === 'Normal' || /^(jewel|flask|map|sanctum)/.test(item.category);
  $('baseName').textContent = base;
  table();
  $('result').hidden = false;
}

function table() {
  $('mods').hidden = !rows.length;
  $('rows').replaceChildren(...rows.map((r, i) => {
    const m = r.m, name = say(EN ? m.text : m.shown || m.text), tr = el('tr', {className: r.on ? '' : 'off'});
    const info = [m.tier && `${T.tier} ${m.tier}`, m.range && `${T.range} ${m.range}`, say(m.note), m.kind === 'prop' && r.on && T.prop].filter(Boolean).join(' · ');
    const tick = el('input', {type: 'checkbox', checked: r.on, onchange: e => {
      const before = free().length;
      r.on = e.target.checked;
      const now = free().length;
      need = need >= before ? now : Math.min(Math.max(need, now ? 1 : 0), now);        // „alle“ bleibt „alle“
      tr.className = r.on ? '' : 'off';
      update();
    }});
    const num = k => {
      const box = el('input', {type: 'number', step: 'any', value: r[k] === null ? '' : r[k], disabled: m.value === null, oninput: e => {
        r[k] = e.target.value === '' || !Number.isFinite(e.target.valueAsNumber) ? null : e.target.valueAsNumber;
        if (!r.on) tick.click(); else update();
      }});
      box.setAttribute('aria-label', `${T[k]}: ${name}`);
      const td = el('td', {className: 'n'}, box); td.dataset.l = T[k];
      return td;
    };
    const must = el('td', {className: 'must'});
    must.dataset.l = m.kind === 'prop' ? '' : T.must;
    if (m.kind !== 'prop') {
      const c = el('input', {type: 'checkbox', checked: r.must, onchange: e => {
        const before = free().length;
        r.must = e.target.checked;
        const now = free().length;
        need = need >= before ? now : Math.min(Math.max(need, now ? 1 : 0), now);
        if (r.must && !r.on) tick.click(); else update();
      }});
      c.setAttribute('aria-label', `${T.must}: ${name}`);
      must.append(c);
    }
    const text = el('span', {}, name);
    if (info) text.append(el('small', {textContent: info}));
    tr.append(el('td', {}, el('label', {}, tick, text)), num('min'), num('max'), must);
    return tr;
  }));
  update();
}
const free = () => rows.filter(r => r.on && r.m.kind !== 'prop' && !r.must);

function update() {
  const n = free().length, on = rows.filter(r => r.on);
  $('needBox').hidden = n < 2;
  if (n > 1) {
    $('need').replaceChildren(...Array.from({length: n}, (_, i) => n - i).map(a => el('option', {value: a, textContent: a === n ? fill(T.all, {n}) : fill(T.some, {a})})));
    $('need').value = need;
    $('of').textContent = fill(T.of, {n});
  }
  $('one').hidden = n > 1 || on.length > 1 || !rows.length;
  $('one').textContent = on.length ? T.only : T.none;
  const build = (k, list = on) => A.trim(A.buildQuery(item, list, k, {status: $('status').value, baseOnly: $('base').checked && !$('baseBox').hidden})), q = build(need);
  $('go').href = A.link($('league').value, q);
  $('loose').hidden = n < 2 || need < 2;
  if (!$('loose').hidden) {
    $('loose').href = A.link($('league').value, build(need - 1));
    $('loose').textContent = fill(T.loose, {a: need - 1, n});
  }
  const s = A.similar(item, on, need), low = s && s.main.min;
  $('near').hidden = !s;
  if (s) {
    const show = v => Math.round(v).toLocaleString(EN ? 'en' : 'de');
    $('near').href = A.link($('league').value, build(s.need, s.rows));
    $('near').textContent = fill(low === null ? T.nearUp : T.near, {w: say(s.main.m.text), a: show(low), b: show(s.max)}) + (s.free > 1 ? fill(T.nearMods, {a: s.need, n: s.free}) : '');
  }
  $('big').hidden = A.cost(q) <= 95;
  $('big').textContent = T.big;
  $('copy').textContent = T.copy;
}

const save = () => store({league: $('league').value, discount: $('discount').value, status: $('status').value});
$('text').addEventListener('input', read);
$('text').addEventListener('focus', e => e.target.select());
$('need').addEventListener('change', e => { need = Number(e.target.value); update(); });
for (const id of ['league', 'status']) $(id).addEventListener('change', () => { save(); if (item) update(); });
$('discount').addEventListener('change', () => { save(); start(); });
$('base').addEventListener('change', start);
$('clear').addEventListener('click', () => { $('text').value = ''; $('base').checked = false; read(); $('text').focus(); });
$('copy').addEventListener('click', async () => {
  try { await navigator.clipboard.writeText($('go').href); $('copy').textContent = T.copied; } catch { message(T.fail); }
});
if ($('text').value) read();                        // Browser stellt den Text beim Zurückgehen wieder her
})();
