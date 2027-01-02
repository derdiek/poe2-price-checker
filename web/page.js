/* Oberfläche der Webversion. Es gibt keine Anfragen an die Trade-Seite, nur der Link führt dorthin. */
(() => {
'use strict';
const A = window.PoE2Item, $ = id => document.getElementById(id), EN = document.documentElement.lang === 'en';
const DIR = document.currentScript.dataset.dir;
const T = EN ? {
  sure: 'All modifiers with a variable value are ticked. Narrow down Min and Max where it matters to you. The rest is ignored.', still: 'The values of this unique are the same on every copy.',
  min: 'Min', max: 'Max', must: 'Required', tier: 'Tier', range: 'possible', of: 'of {n} ticked modifiers must match', all: 'all', some: 'at least {a}',
  loose: 'Looser: at least {a} of {n}', near: 'Similar {w}: {a} to {b}', nearUp: 'Similar {w}: up to {b}', nearMods: ', at least {a} of {n}', only: 'The one ticked modifier must match.', none: 'No modifier ticked: the search only uses the item type.', prop: 'always counts',
  noitem: 'This is not a Path of Exile 2 item. Hover the item in the game, press Ctrl+C and paste the text here. The game must be set to English or German.',
  noname: 'The copied text has no item name. Please copy the item again.', load: 'The item data could not be loaded. Please reload the page.',
  big: 'This search is probably too large for visitors who are not logged in on the trade site. Untick some modifiers or log in there.',
  cut: 'The item has more values than the trade site allows without a login. The most important ones are ticked.',
  unknown: 'Not recognized, so not part of the search: ', unid: 'This item is unidentified, so its modifiers are unknown.', copied: 'Copied', copy: 'Copy link',
  noMods: 'The possible modifiers of this unique are not known. You can search by name only.', all3: 'Modifiers',
  unique: 'Unique', level: 'Gem level', clean: 'not corrupted', noName: 'No item with this name.',
  pre: 'Prefixes', suf: 'Suffixes', des: 'desecrated', any: 'any', all1: 'All', pick: 'Choose …', anyTier: 'any tier', from: 'from item level', avg: 'average', nothing: 'No modifier matches your search.', twice: 'adds up with another chosen modifier',
  limit: 'An item has at most {p} prefixes and {s} suffixes. That is why at most {a} of your {n} modifiers can be required.',
  over: 'An item has at most {p} prefixes and {s} suffixes. With this many required modifiers there will be no results.', gone: 'Not possible on this item, so removed: ',
  corrupted: 'corrupted', ilvl: 'item level', fail: 'Copying did not work. Right-click the blue button and copy the link there.'
} : {
  sure: 'Alle Modifier mit veränderlichem Wert sind angehakt. Grenze mit Min und Max ein, was dir wichtig ist. Der Rest bleibt egal.', still: 'Die Werte dieses Uniques sind bei jedem Exemplar gleich.',
  min: 'Min', max: 'Max', must: 'Pflicht', tier: 'Tier', range: 'möglich', of: 'von {n} angehakten Modifiern müssen passen', all: 'alle', some: 'mindestens {a}',
  loose: 'Lockerer: mindestens {a} von {n}', near: 'Ähnliche Werte: {w} {a} bis {b}', nearUp: 'Ähnliche Werte: {w} bis {b}', nearMods: ', mindestens {a} von {n}', only: 'Der eine angehakte Modifier muss passen.', none: 'Kein Modifier angehakt: gesucht wird nur nach der Art des Items.', prop: 'zählt immer',
  noitem: 'Das ist kein Item aus Path of Exile 2. Zeig im Spiel auf das Item, drück Strg+C und füg den Text hier ein. Das Spiel muss auf Deutsch oder Englisch laufen.',
  noname: 'Im kopierten Text fehlt der Name des Items. Bitte kopier es noch einmal.', load: 'Die Item-Daten konnten nicht geladen werden. Bitte lade die Seite neu.',
  big: 'Diese Suche ist wahrscheinlich zu groß, wenn du auf der Trade-Seite nicht angemeldet bist. Nimm ein paar Haken weg oder melde dich dort an.',
  cut: 'Das Item hat mehr Werte, als die Trade-Seite ohne Anmeldung erlaubt. Angehakt sind die wichtigsten.',
  unknown: 'Nicht erkannt und deshalb nicht in der Suche: ', unid: 'Das Item ist nicht identifiziert, seine Modifier sind deshalb unbekannt.', copied: 'Kopiert', copy: 'Link kopieren',
  noMods: 'Welche Modifier dieses Unique haben kann, ist nicht bekannt. Hier geht nur die Suche nach dem Namen.', all3: 'Modifier',
  unique: 'Unique', level: 'Gemmenstufe', clean: 'nicht verderbt', noName: 'Kein Item mit diesem Namen.',
  pre: 'Präfixe', suf: 'Suffixe', des: 'entweiht', any: 'egal', all1: 'Alle', pick: 'Auswählen …', anyTier: 'Stufe egal', from: 'ab Gegenstandsstufe', avg: 'Durchschnitt', nothing: 'Kein Modifier passt zu deiner Eingabe.', twice: 'wird mit einem anderen gewählten Modifier zusammengezählt',
  limit: 'Ein Item hat höchstens {p} Präfixe und {s} Suffixe. Deshalb können höchstens {a} deiner {n} Modifier verlangt werden.',
  over: 'Ein Item hat höchstens {p} Präfixe und {s} Suffixe. Mit so vielen Pflichtwerten gibt es keine Treffer.', gone: 'Auf diesem Item nicht möglich und deshalb entfernt: ',
  corrupted: 'verderbt', ilvl: 'Gegenstandsstufe', fail: 'Kopieren hat nicht geklappt. Klick mit rechts auf den blauen Knopf und kopier dort den Link.'
};
const NAMES = {'DPS gesamt': 'Total DPS', 'Physische DPS': 'Physical DPS', 'Elementare DPS': 'Elemental DPS', 'Rüstung': 'Armour', 'Ausweichen': 'Evasion',
  'Energieschild': 'Energy Shield', 'Blockchance': 'Block chance', 'Summe Elementarwiderstände': 'Total elemental resistance',
  'in DPS enthalten': 'included in DPS', 'in Abwehrwert enthalten': 'included in the defence value', 'in Spirit enthalten': 'included in Spirit',
  'in Summe Ele-Res enthalten': 'included in total elemental resistance', 'fester Wert': 'fixed value', 'Salbung, austauschbar': 'anointment, replaceable',
  'Rune, austauschbar': 'rune, replaceable', 'Skill der Basis': 'skill of the base', 'Basiswert': 'base value'};
const say = s => EN && NAMES[s] || s, fill = (s, o) => s.replace(/\{(\w)\}/g, (_, k) => o[k]);
const el = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
let item = null, rows = [], need = 0, run = 0;
let lists = null, kind = null, picks = new Map(), building = false;      // Item zusammenstellen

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

/* Mehrere Zeilen sind ein kopiertes Item, eine Zeile ist ein Name. Leeres Feld: Item von 0 zusammenstellen. */
async function read() {
  const text = $('text').value, mine = ++run, copied = /\n/.test(text.trim());
  $('text').className = copied ? 'copied' : '';
  if (!copied) {
    if (named && !text.trim()) { drop(); if (kind && building) showVariant(); }
    build();
    return findNames();
  }
  drop(); closeNames();
  let found;
  try {
    const parser = await ready;
    if (A.isGerman(text) && !parser.german) parser.german = new A.German(await (german = german || get('de.json')));
    if (mine !== run) return;
    found = parser.parse(text);
  } catch (e) {
    if (mine !== run) return;
    german = A.isGerman(text) && !(e instanceof A.ParseError) ? null : german;
    await build();                                  // nichts Brauchbares: die Auswahl bleibt stehen
    if (mine === run) message(e instanceof A.ParseError ? T[e.message] : T.load);
    return;
  }
  building = false;
  view();
  item = found;
  start();
}
function view() {
  $('result').classList.toggle('bar', building);
  $('discountBox').hidden = building; $('choose').hidden = !building;
  if (!building) $('picker').hidden = true;
}
async function build() {
  const mine = run;
  if (!lists) {
    try { lists = await get('mods.json'); } catch { if (mine === run) message(T.load); return; }
    $('kind').replaceChildren(el('option', {value: '', textContent: T.pick}), ...lists.classes.map((c, i) => el('option', {value: i, textContent: EN ? c[0] : c[1]})));
  }
  if (mine !== run) return;
  const back = building && item;                    // war schon offen, nichts neu zeichnen
  building = true;
  view();
  message();
  if (back) return;
  if (named && named.length < 6) showNamed(); else if (kind) showVariant(); else showClass();
}

/* Vorauswahl neu setzen: nach dem Einfügen und wenn Abschlag oder Basis geändert wird */
function start() {
  if (!item || item.built) return;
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
  $('mods').hidden = !rows.length || !!item.built;
  $('rows').replaceChildren(...rows.map((r, i) => {
    const m = r.m, name = say(EN ? m.text : m.shown || m.text), tr = el('tr', {className: r.on ? '' : 'off'});
    const info = [m.tier && `${T.tier} ${m.tier}`, m.range && `${T.range} ${m.range}`, say(m.note), m.kind === 'prop' && r.on && T.prop].filter(Boolean).join(' · ');
    const tick = el('input', {type: 'checkbox', checked: r.on, onchange: e => {
      const before = full();
      r.on = e.target.checked;
      const now = full();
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
        const before = full();
        r.must = e.target.checked;
        const now = full();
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
/* Was jedes Exemplar eines Uniques hat, kommt erst mit einer Grenze in die Suche. */
const idle = r => r.pick && r.pick.sure && r.min === null && r.max === null;
const free = () => rows.filter(r => r.on && !idle(r) && r.m.kind !== 'prop' && !r.must);
/* So viele Modifier kann ein Item höchstens zu viel haben: mehr als drei Präfixe oder Suffixe gibt es nicht. */
function excess() {
  if (!item || !item.built) return 0;
  const n = [0, 0];
  for (const p of picks.values()) if (p.rows.some(r => r.on && rows.includes(r))) n[p.mod[0]]++;
  return Math.max(0, n[0] - item.limit) + Math.max(0, n[1] - item.limit);
}
const full = () => { const n = free().length; return n ? Math.max(1, n - excess()) : 0; };

function update() {
  const n = free().length, on = rows.filter(r => r.on && !idle(r)), top = full(), over = excess();
  need = Math.min(need, top);
  $('limit').hidden = !over;
  if (over) $('limit').textContent = fill(n > over ? T.limit : T.over, {p: item.limit, s: item.limit, a: top, n});
  $('needBox').hidden = n < 2;
  if (n > 1) {
    $('need').replaceChildren(...Array.from({length: top}, (_, i) => top - i).map(a => el('option', {value: a, textContent: a === n ? fill(T.all, {n}) : fill(T.some, {a})})));
    $('need').value = need;
    $('of').textContent = fill(T.of, {n});
  }
  $('one').hidden = item.simple && !rows.length || n > 1 || on.length > 1 || !rows.length;
  $('one').textContent = on.length ? T.only : rows.some(idle) ? T.sure : T.none;
  const build = (k, list = on) => A.trim(A.buildQuery(item, list, k, {status: $('status').value, baseOnly: $('base').checked && !$('baseBox').hidden})), q = build(need);
  $('go').href = A.link($('league').value, q);
  $('url').value = $('go').href.replace(/%(22|7B|7D|3A|2C|5B|5D)/g, decodeURIComponent);      // lesbarer, bleibt aber ein gültiger Link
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

/* ---------- Item zusammenstellen: Itemart wählen, dann stehen nur Modifier da, die darauf möglich sind ---------- */
const number = v => Math.abs(v).toLocaleString(EN ? 'en' : 'de', {maximumFractionDigits: 2});
const span = ([a, b]) => a === b ? number(a) : Math.abs(a) < Math.abs(b) ? `${number(a)}–${number(b)}` : `${number(b)}–${number(a)}`;
const signed = v => (v < 0 ? '−' : '') + number(v);
const reach = (a, b) => a === b ? signed(a) : a < 0 ? `${signed(a)} ${EN ? 'to' : 'bis'} ${signed(b)}` : `${number(a)}–${number(b)}`;
const sign = m => JSON.stringify([m[0], m[1], m[2].map(s => s[2])]);
const title = m => m[2].map(s => !EN && s[1] || s[0]).join('\n');

function tierBox(r, name) {
  const {mod, rows: mine} = r.pick, part = mine.indexOf(r), two = (r.m.text.match(/#/g) || []).length > 1;
  const box = el('select', {className: 'tier', onchange: e => {
    r.pick.tier = e.target.value;
    mine.forEach((x, i) => {
      if (x.m.value === null) return;
      const v = r.pick.tier === '' ? null : mod[3][r.pick.tier][i + 1];
      x.min = v && !x.m.lower ? v[0] : null;
      x.max = v && x.m.lower ? v[1] : null;
    });
    fields(r.pick);
    update();
  }}, el('option', {value: '', textContent: r.m.range ? `${T.any} (${r.m.range})` : T.anyTier}),
  ...mod[3].map((t, i) => el('option', {value: i, textContent: `${T.tier} ${i + 1}: ${two ? T.avg + ' ' : ''}${span(t[part + 1])} (${T.from} ${t[0]})`})));
  box.value = r.pick.tier;
  box.setAttribute('aria-label', `${T.tier}: ${name}`);
  return box;
}
/* Eingaben zu einem Wert, direkt unter dem angehakten Modifier */
function inputs(r, name) {
  const num = k => {
    const sure = r.pick && r.pick.sure, edge = sure && r.m.span[k === 'min' ? 0 : 1];
    const box = el('input', {type: 'number', step: 'any', placeholder: T[k], value: r[k] !== null ? r[k] : sure ? edge : '', oninput: e => {
      const all = need >= full(), v = e.target.valueAsNumber;
      r[k] = e.target.value === '' || !Number.isFinite(v) || sure && (k === 'min' ? v <= edge : v >= edge) ? null : v;      // ganzer Bereich: schränkt nichts ein
      if (sure) need = all ? full() : Math.min(Math.max(need, 1), full());
      if (r.m.kind === 'prop' && !r.on) { r.on = r.tick.checked = true; }
      update();
    }});
    box.setAttribute('aria-label', `${T[k]}: ${name}`);
    return box;
  };
  return r.m.value === null ? [] : [num('min'), num('max')];
}
function fields(p) {
  if (!p.box) return;
  p.box.replaceChildren(...p.rows.map(r => {
    const name = !EN && r.m.shown || r.m.text, line = el('div', {className: 'line'});
    if (p.mod[0] !== 3) {
      if (p.rows.length > 1) line.append(el('small', {textContent: r.tiers || !r.m.range ? name : `${name} · ${r.m.range}`}));
    }
    if (!rows.includes(r)) { line.append(el('small', {textContent: T.twice})); return line; }
    if (r.tiers) line.append(tierBox(r, name));
    const c = el('input', {type: 'checkbox', checked: r.must, onchange: e => {
      const all = need >= full();
      r.must = e.target.checked;
      need = all ? full() : Math.min(Math.max(need, 1), full());
      update();
    }});
    line.append(...inputs(r, name));
    if (p.mod[0] === 3 && r.m.range) line.append(el('small', {className: 'reach', textContent: `${T.range} ${r.m.range}`}));
    if (!p.sure) line.append(el('label', {className: 'req'}, c, T.must));
    c.setAttribute('aria-label', `${T.must}: ${name}`);
    return line;
  }));
}
function choose(i) {
  const mod = lists.mods[i], p = {mod, tier: '', rows: []};
  p.rows = mod[2].map(([text, de, ids, lower], k) => {
    const values = mod[3].map(t => t[k + 1]), flat = values.flat(), none = flat[0] === null;
    const m = {text, shown: de, kind: 'explicit', value: none ? null : flat[0], ids, lower, key: false, prop: '', tier: null, minor: false,
      note: mod[1] ? T.des : '', span: none ? null : [Math.min(...flat), Math.max(...flat)], range: none ? '' : reach(Math.min(...flat), Math.max(...flat))};
    return {m, on: true, min: null, max: null, must: false, pick: p};
  });
  const first = p.rows.find(r => r.m.value !== null);
  if (first && mod[0] !== 3) first.tiers = true;
  return p;
}
/* Zeilen neu zusammenstellen. Gleiche Werte aus zwei Modifiern zählt die Trade-Seite zusammen, deshalb stehen sie nur einmal da. */
function collect() {
  const was = need >= full();
  rows = item.props.slice();
  const seen = new Set();
  for (const p of picks.values()) for (const r of p.rows) {
    const id = r.m.ids[0];
    if (seen.has(id)) continue;
    seen.add(id);
    rows.push(r);
  }
  need = was ? full() : Math.min(Math.max(need, 1), full());
  item.corrupted = !!item.dirty || [...picks.values()].some(p => p.mod[0] === 2);       // sonst schließt die Suche verderbte Items aus
  if (item.clean) item.clean.checked = !item.corrupted;
  for (const p of picks.values()) fields(p);
  update();
}
/* ---------- Namenssuche: Vorschläge mit Farbe der Seltenheit und Art des Items ---------- */
let sures = new Set();                                // feste Modifier des gewählten Uniques
let names = null, named = null, hits = [], at = -1;
const plain = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[’`]/g, "'");
/* Modifier eines Uniques, einer Gemme oder Währung gelten nur dort */
function drop() { if (named && named.length < 6) { kind = item = null; picks.clear(); } named = null; }
function forget() { run++; drop(); $('text').value = $('text').className = ''; closeNames(); }
function closeNames() {
  $('hits').hidden = true; at = -1;
  $('text').setAttribute('aria-expanded', 'false'); $('text').removeAttribute('aria-activedescendant');
}
async function findNames() {
  if (!names) {
    try {
      const d = await (findNames.load = findNames.load || get('names.json'));
      names = names || {sorts: d.sorts, all: d.names.map(n => ({n, keys: [plain(n[0]), plain(n[1])], rune: /^Rune(forged|mastered) /.test(n[3] || n[0])}))};
    } catch { findNames.load = null; message(T.load); return; }
  }
  const text = plain($('text').value.trim());
  if (text.length < 2 || text.includes('\n') || document.activeElement !== $('text')) return closeNames();
  const words = text.split(/\s+/);
  const rank = x => Math.min(...x.keys.map((k, i) => !words.every(w => k.includes(w)) ? 99
    : (k === text ? 0 : k.startsWith(text) ? 2 : words.every(w => (' ' + k).includes(' ' + w)) ? 4 : 6) + (i === (EN ? 0 : 1) ? 0 : 1)));
  hits = names.all.map(x => [rank(x), x]).filter(h => h[0] < 99)
    .sort((a, b) => a[0] - b[0] || a[1].rune - b[1].rune || (names.sorts[b[1].n[2]][0] === 'unique') - (names.sorts[a[1].n[2]][0] === 'unique') || a[1].keys[0].length - b[1].keys[0].length)
    .slice(0, 40).map(h => h[1].n);
  at = -1;
  $('hits').replaceChildren(...(hits.length ? hits : [null]).map((n, i) => {
    if (!n) return el('li', {className: 'none', textContent: T.noName});
    const [color, en, de] = names.sorts[n[2]], li = el('li', {id: 'hit' + i, className: color}), other = EN ? '' : n[0] !== n[1] ? n[0] : '';
    li.setAttribute('role', 'option'); li.setAttribute('aria-selected', 'false');
    const left = el('span', {}, el('b', {textContent: EN ? n[0] : n[1]}));
    if (other) left.append(el('small', {textContent: other}));
    li.append(left, el('span', {className: 'sort', textContent: [color === 'unique' && T.unique, EN ? en : de, EN ? n[3] : n[4]].filter(Boolean).join(' · ')}));
    li.addEventListener('mousedown', e => e.preventDefault());      // Feld behält den Fokus
    li.addEventListener('click', () => takeName(n));
    return li;
  }));
  $('hits').hidden = false; $('hits').scrollTop = 0;
  $('text').setAttribute('aria-expanded', 'true');
}
function takeName(n) {
  const color = names.sorts[n[2]][0];
  closeNames();
  picks.clear(); $('find').value = ''; named = null;
  if (n.length > 5) { $('kind').value = n[5]; showClass(); $('variant').value = n[6]; }
  named = n;
  $('text').value = EN ? n[0] : n[1]; $('text').className = color;
  if (n.length > 5) showVariant(); else { $('kind').value = ''; showNamed(); }
}
/* Uniques, Gemmen, Währung: gesucht wird nur nach dem Namen */
function showNamed() {
  const [color, sort] = names.sorts[named[2]], gem = color === 'gem' && sort !== 'Uncut Gem', unique = color === 'unique';
  const every = unique && lists.uniques[named[0]], vary = every && lists.vary[named[0]] || [];
  const sure = (every || []).filter(i => lists.mods[i][0] === 3 && !vary.includes(i)), still = sure.filter(i => { const v = lists.mods[i][3][0][1]; return v[0] === v[1]; });
  const own = every && every.filter(i => !still.includes(i));          // bei jedem Exemplar gleiche Modifier sind kein Suchwert
  picks.clear();
  for (const i of sure) if (!still.includes(i)) { const p = choose(i); p.sure = true; picks.set(sign(p.mod), p); }
  kind = own ? ['', '', '', [], own] : null; rows = []; need = 0;
  item = {built: true, simple: true, rarity: unique ? 'Unique' : 'Normal', category: '', base: unique ? named[3] : named[0], name: unique ? named[0] : '', limit: own ? 99 : 3,
    mods: [], props: [], unknown: [], corrupted: !(gem || unique)};
  message(...(unique && !own ? [T.noMods] : own && !own.some(i => lists.mods[i][0] !== 2) ? [T.still] : []));
  sures = new Set(picks.keys());
  $('name').textContent = $('info').textContent = ''; $('baseBox').hidden = $('variantBox').hidden = true;
  const box = $('props'), tick = el('input', {type: 'checkbox', checked: true, onchange: e => { item.dirty = !e.target.checked; if (kind) collect(); else { item.corrupted = item.dirty; update(); } }});
  item.clean = tick;
  box.replaceChildren(el('div', {className: 'line'}, el('label', {}, tick, T.clean)));
  if (gem) box.prepend(el('div', {className: 'line'}, el('label', {}, T.level, el('input', {type: 'number', min: 1, max: 40, placeholder: T.min, oninput: e => {
    item.gemLevel = e.target.valueAsNumber || 0; update();
  }}))));
  box.hidden = false;
  $('picker').classList.toggle('plain', !own);
  $('picker').hidden = !(gem || unique); $('result').hidden = false;
  if (own) { need = Infinity; listMods(); collect(); } else update();
}
$('text').addEventListener('blur', closeNames);
$('text').addEventListener('keydown', e => {
  const open = !$('hits').hidden && hits.length;
  if (e.key === 'Escape') return closeNames();
  if (e.key === 'Enter' && open) { e.preventDefault(); return takeName(hits[Math.max(at, 0)]); }
  if (e.key === 'Enter' && !/\n/.test(e.target.value.trim())) return e.preventDefault();
  if (!open || e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
  e.preventDefault();
  at = (at + (e.key === 'ArrowDown' ? 1 : at < 0 ? 0 : -1) + hits.length) % hits.length;
  [...$('hits').children].forEach((li, i) => li.setAttribute('aria-selected', i === at));
  $('hit' + at).scrollIntoView({block: 'nearest'});
  $('text').setAttribute('aria-activedescendant', 'hit' + at);
});
function showClass() {
  const c = lists.classes[$('kind').value], box = $('variant');
  kind = null;
  if (!c) { item = null; picks.clear(); $('variantBox').hidden = $('picker').hidden = $('result').hidden = true; message(); return; }
  box.replaceChildren(...c[4].map((v, i) => el('option', {value: i, textContent: (EN ? v[0] : v[1]) || T.any})));
  $('variantBox').hidden = c[4].length < 2;
  showVariant();
}
function showVariant() {
  const c = lists.classes[$('kind').value], v = c[4][$('variant').value || 0];
  kind = v;
  const prop = (prop, text, on) => ({m: {text, shown: '', kind: 'prop', prop, value: 0, ids: [], note: '', range: '', key: false, lower: false}, on, min: on ? 1 : null, max: null, must: false});
  const weapon = c[2].startsWith('weapon') && !/wand|staff|sceptre|trap/.test(c[2].replace('warstaff', '')), armour = /^armour\.(?!quiver)/.test(c[2]);
  item = {built: true, rarity: 'Rare', category: c[2], base: named ? named[0] : v[2], exact: !!named || !!v[2], limit: c[3], name: '', mods: [], unknown: [], corrupted: false,
    props: [...(weapon ? [prop('dps', 'DPS gesamt', false), prop('pdps', 'Physische DPS', false), prop('edps', 'Elementare DPS', false)] : []),
      ...(armour ? [['ar', 'Rüstung'], ['ev', 'Ausweichen'], ['es', 'Energieschild']].filter(([p]) => !v[3].length || v[3].includes(p)).map(([p, t]) => prop(p, t, !named && v[3].includes(p))) : [])]};
  const same = new Map(v[4].map(i => [sign(lists.mods[i]), i])), gone = [], kept = new Map();
  for (const [key, p] of picks) if (same.has(key)) {
    const q = choose(same.get(key));                // Werte behalten, aber die Stufen dieser Itemart nehmen
    q.rows.forEach((r, k) => Object.assign(r, {on: p.rows[k].on, min: p.rows[k].min, max: p.rows[k].max, must: p.rows[k].must}));
    kept.set(key, q);
  } else gone.push(title(p.mod).replace(/\n/g, ' / '));
  picks = kept;
  message(...(gone.length ? [T.gone + gone.join('; ')] : []));
  $('name').textContent = $('info').textContent = '';
  $('baseBox').hidden = true;
  $('picker').classList.remove('plain');
  $('props').hidden = !item.props.length;
  $('props').replaceChildren(...item.props.map(r => {
    const text = say(r.m.text);
    r.tick = el('input', {type: 'checkbox', checked: r.on, onchange: e => { r.on = e.target.checked; update(); }});
    return el('div', {className: 'line'}, el('label', {}, r.tick, text), ...inputs(r, text));
  }));
  $('picker').hidden = $('result').hidden = false;
  need = Infinity;
  listMods();
  collect();
}
function listMods() {
  const words = $('find').value.toLowerCase().split(/\s+/).filter(Boolean);
  for (const side of [0, 1, 2]) {
    const found = kind[4].map(i => lists.mods[i]).filter(m => (m[0] === side || m[0] === 3 && !side) && (picks.has(sign(m)) || words.every(w => m[2].some(s => (s[0] + ' ' + s[1]).toLowerCase().includes(w)))));
    if (!EN) found.sort((a, b) => a[1] - b[1] || title(a).replace(/^[+#% ]+/, '').localeCompare(title(b).replace(/^[+#% ]+/, ''), 'de'));
    const whole = side < 2 && kind[4].some(i => lists.mods[i][0] === 3), box0 = $('side' + side).parentNode;      // Uniques: eine Liste statt Präfixe und Suffixe
    if (!side) { box0.firstChild.dataset.t = box0.firstChild.dataset.t || box0.firstChild.textContent; box0.firstChild.textContent = whole ? T.all3 : box0.firstChild.dataset.t; }
    if (side < 2) box0.classList.toggle('whole', whole);
    if (side === 1) box0.hidden = whole;
    if (side === 2) { $('corrupt').hidden = !kind[4].some(i => lists.mods[i][0] === 2); if (found.length && words.length || found.some(m => picks.has(sign(m)))) $('corrupt').open = true; }
    found.sort((a, b) => picks.has(sign(b)) - picks.has(sign(a)));      // Angehaktes steht beim Suchen und Wechseln oben
    $('side' + side).replaceChildren(...found.map(m => {
      const key = sign(m), text = el('span', {}, title(m)), box = el('div', {className: 'more'}), cell = el('div', {className: 'mod'});
      if (m[1]) text.append(el('small', {textContent: T.des}));
      const show = () => { const p = picks.get(key); if (p) p.box = box; box.hidden = !p; cell.classList.toggle('on', !!p); };
      cell.append(el('label', {}, el('input', {type: 'checkbox', checked: picks.has(key), onchange: e => {
        if (e.target.checked) { const p = choose(lists.mods.indexOf(m)); p.sure = m[0] === 3 && sures.has(key); picks.set(key, p); } else picks.delete(key);
        show();
        collect();
      }}), text), box);
      show();
      if (picks.has(key)) fields(picks.get(key));
      return cell;
    }), ...(found.some(m => !words.length || !picks.has(sign(m))) ? [] : [el('p', {textContent: T.nothing})]));
  }
}
$('kind').addEventListener('change', () => { forget(); showClass(); });
$('variant').addEventListener('change', () => { forget(); showVariant(); });
$('find').addEventListener('input', listMods);
$('url').addEventListener('focus', e => e.target.select());

const save = () => store({league: $('league').value, discount: $('discount').value, status: $('status').value});
$('text').addEventListener('input', read);
$('text').addEventListener('focus', e => e.target.select());
$('need').addEventListener('change', e => { need = Number(e.target.value); update(); });
for (const id of ['league', 'status']) $(id).addEventListener('change', () => { save(); if (item) update(); });
$('discount').addEventListener('change', () => { save(); start(); });
$('base').addEventListener('change', start);
$('clear').addEventListener('click', () => { $('find').value = $('kind').value = ''; $('base').checked = false; forget(); kind = item = null; picks.clear(); read(); $('text').focus(); });
$('copy').addEventListener('click', async () => {
  try { await navigator.clipboard.writeText($('go').href); $('copy').textContent = T.copied; } catch { message(T.fail); }
});
read();                                              // der Browser stellt den Text beim Zurückgehen wieder her
})();
