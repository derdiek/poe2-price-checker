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
  pre: 'Prefixes', suf: 'Suffixes', des: 'desecrated', any: 'any', all1: 'All', pick: 'Choose …', anyTier: 'any tier', from: 'from item level', avg: 'average', nothing: 'No modifier matches your search.', twice: 'adds up with another chosen modifier',
  limit: 'An item has at most {p} prefixes and {s} suffixes. That is why at most {a} of your {n} modifiers can be required.',
  over: 'An item has at most {p} prefixes and {s} suffixes. With this many required modifiers there will be no results.', gone: 'Not possible on this item, so removed: ',
  corrupted: 'corrupted', ilvl: 'item level', fail: 'Copying did not work. Right-click the blue button and copy the link there.'
} : {
  min: 'Min', max: 'Max', must: 'Pflicht', tier: 'Tier', range: 'möglich', of: 'von {n} angehakten Modifiern müssen passen', all: 'alle', some: 'mindestens {a}',
  loose: 'Lockerer: mindestens {a} von {n}', near: 'Ähnliche Werte: {w} {a} bis {b}', nearUp: 'Ähnliche Werte: {w} bis {b}', nearMods: ', mindestens {a} von {n}', only: 'Der eine angehakte Modifier muss passen.', none: 'Kein Modifier angehakt: gesucht wird nur nach der Art des Items.', prop: 'zählt immer',
  noitem: 'Das ist kein Item aus Path of Exile 2. Zeig im Spiel auf das Item, drück Strg+C und füg den Text hier ein. Das Spiel muss auf Deutsch oder Englisch laufen.',
  noname: 'Im kopierten Text fehlt der Name des Items. Bitte kopier es noch einmal.', load: 'Die Item-Daten konnten nicht geladen werden. Bitte lade die Seite neu.',
  big: 'Diese Suche ist wahrscheinlich zu groß, wenn du auf der Trade-Seite nicht angemeldet bist. Nimm ein paar Haken weg oder melde dich dort an.',
  cut: 'Das Item hat mehr Werte, als die Trade-Seite ohne Anmeldung erlaubt. Angehakt sind die wichtigsten.',
  unknown: 'Nicht erkannt und deshalb nicht in der Suche: ', unid: 'Das Item ist nicht identifiziert, seine Modifier sind deshalb unbekannt.', copied: 'Kopiert', copy: 'Link kopieren',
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

/* Leeres Feld: Item von 0 zusammenstellen. Steht ein lesbares Item drin, gilt dieses. */
async function read() {
  const text = $('text').value, mine = ++run;
  if (!text.trim()) return build();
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
  if (kind) showVariant(); else showClass();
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
const free = () => rows.filter(r => r.on && r.m.kind !== 'prop' && !r.must);
/* So viele Modifier kann ein Item höchstens zu viel haben: mehr als drei Präfixe oder Suffixe gibt es nicht. */
function excess() {
  if (!item || !item.built) return 0;
  const n = [0, 0];
  for (const p of picks.values()) if (p.rows.some(r => r.on && rows.includes(r))) n[p.mod[0]]++;
  return Math.max(0, n[0] - item.limit) + Math.max(0, n[1] - item.limit);
}
const full = () => { const n = free().length; return n ? Math.max(1, n - excess()) : 0; };

function update() {
  const n = free().length, on = rows.filter(r => r.on), top = full(), over = excess();
  need = Math.min(need, top);
  $('limit').hidden = !over;
  if (over) $('limit').textContent = fill(n > over ? T.limit : T.over, {p: item.limit, s: item.limit, a: top, n});
  $('needBox').hidden = n < 2;
  if (n > 1) {
    $('need').replaceChildren(...Array.from({length: top}, (_, i) => top - i).map(a => el('option', {value: a, textContent: a === n ? fill(T.all, {n}) : fill(T.some, {a})})));
    $('need').value = need;
    $('of').textContent = fill(T.of, {n});
  }
  $('one').hidden = n > 1 || on.length > 1 || !rows.length;
  $('one').textContent = on.length ? T.only : T.none;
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
    const box = el('input', {type: 'number', step: 'any', placeholder: T[k], value: r[k] === null ? '' : r[k], oninput: e => {
      r[k] = e.target.value === '' || !Number.isFinite(e.target.valueAsNumber) ? null : e.target.valueAsNumber;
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
    if (p.rows.length > 1) line.append(el('small', {textContent: r.tiers || !r.m.range ? name : `${name} · ${r.m.range}`}));
    if (!rows.includes(r)) { line.append(el('small', {textContent: T.twice})); return line; }
    if (r.tiers) line.append(tierBox(r, name));
    const c = el('input', {type: 'checkbox', checked: r.must, onchange: e => {
      const all = need >= full();
      r.must = e.target.checked;
      need = all ? full() : Math.min(Math.max(need, 1), full());
      update();
    }});
    line.append(...inputs(r, name), el('label', {className: 'req'}, c, T.must));
    c.setAttribute('aria-label', `${T.must}: ${name}`);
    return line;
  }));
}
function choose(i) {
  const mod = lists.mods[i], p = {mod, tier: '', rows: []};
  p.rows = mod[2].map(([text, de, ids, lower], k) => {
    const values = mod[3].map(t => t[k + 1]), flat = values.flat(), none = flat[0] === null;
    const m = {text, shown: de, kind: 'explicit', value: none ? null : flat[0], ids, lower, key: false, prop: '', tier: null, minor: false,
      note: mod[1] ? T.des : '', range: none ? '' : span([Math.min(...flat.map(Math.abs)), Math.max(...flat.map(Math.abs))])};
    return {m, on: true, min: null, max: null, must: false, pick: p};
  });
  const first = p.rows.find(r => r.m.value !== null);
  if (first) first.tiers = true;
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
  item.corrupted = [...picks.values()].some(p => p.mod[0] === 2);       // sonst schließt die Suche verderbte Items aus
  for (const p of picks.values()) fields(p);
  update();
}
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
  item = {built: true, rarity: 'Rare', category: c[2], base: v[2], exact: !!v[2], limit: c[3], name: '', mods: [], unknown: [], corrupted: false,
    props: [...(weapon ? [prop('dps', 'DPS gesamt', false), prop('pdps', 'Physische DPS', false), prop('edps', 'Elementare DPS', false)] : []),
      ...(armour ? [['ar', 'Rüstung'], ['ev', 'Ausweichen'], ['es', 'Energieschild']].filter(([p]) => !v[3].length || v[3].includes(p)).map(([p, t]) => prop(p, t, v[3].includes(p))) : [])]};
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
    const found = kind[4].map(i => lists.mods[i]).filter(m => m[0] === side && (picks.has(sign(m)) || words.every(w => m[2].some(s => (s[0] + ' ' + s[1]).toLowerCase().includes(w)))));
    if (!EN) found.sort((a, b) => a[1] - b[1] || title(a).replace(/^[+#% ]+/, '').localeCompare(title(b).replace(/^[+#% ]+/, ''), 'de'));
    if (side === 2) { $('corrupt').hidden = !kind[4].some(i => lists.mods[i][0] === 2); if (found.length && words.length || found.some(m => picks.has(sign(m)))) $('corrupt').open = true; }
    found.sort((a, b) => picks.has(sign(b)) - picks.has(sign(a)));      // Angehaktes steht beim Suchen und Wechseln oben
    $('side' + side).replaceChildren(...found.map(m => {
      const key = sign(m), text = el('span', {}, title(m)), box = el('div', {className: 'more'}), cell = el('div', {className: 'mod'});
      if (m[1]) text.append(el('small', {textContent: T.des}));
      const show = () => { const p = picks.get(key); if (p) p.box = box; box.hidden = !p; cell.classList.toggle('on', !!p); };
      cell.append(el('label', {}, el('input', {type: 'checkbox', checked: picks.has(key), onchange: e => {
        if (e.target.checked) picks.set(key, choose(lists.mods.indexOf(m))); else picks.delete(key);
        show();
        collect();
      }}), text), box);
      show();
      if (picks.has(key)) fields(picks.get(key));
      return cell;
    }), ...(found.some(m => !words.length || !picks.has(sign(m))) ? [] : [el('p', {textContent: T.nothing})]));
  }
}
$('kind').addEventListener('change', showClass);
$('variant').addEventListener('change', showVariant);
$('find').addEventListener('input', listMods);
$('url').addEventListener('focus', e => e.target.select());

const save = () => store({league: $('league').value, discount: $('discount').value, status: $('status').value});
$('text').addEventListener('input', read);
$('text').addEventListener('focus', e => e.target.select());
$('need').addEventListener('change', e => { need = Number(e.target.value); update(); });
for (const id of ['league', 'status']) $(id).addEventListener('change', () => { save(); if (item) update(); });
$('discount').addEventListener('change', () => { save(); start(); });
$('base').addEventListener('change', start);
$('clear').addEventListener('click', () => { $('text').value = $('find').value = $('kind').value = ''; $('base').checked = false; kind = item = null; picks.clear(); read(); $('text').focus(); });
$('copy').addEventListener('click', async () => {
  try { await navigator.clipboard.writeText($('go').href); $('copy').textContent = T.copied; } catch { message(T.fail); }
});
read();                                              // der Browser stellt den Text beim Zurückgehen wieder her
})();
