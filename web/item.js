/* LootScale, Webversion: liest einen kopierten Item-Text und baut daraus eine Suche für die offizielle Trade-Seite.
   Übertragung von pricecheck/item.py, german.py und trade.py. Läuft vollständig im Browser. GPL 3.
   Deutsche Sprachdaten: Trade-API und Exiled Exchange 2 (MIT License, Copyright (c) 2020 Alexander Drozdov). */
(function (root) {
'use strict';
const NUM = '[+-]?\\d+(?:\\.\\d+)?';
const ROLL = /(?<=\d)\([+-]?[\d.]+(?:[-–—][+-]?[\d.]+)?\)/g;
const OPEN = /\((?:\.\.\.|…)\)/;                          // zufällig aus vielen gewählter Modifier
const TAG = / \((rune|added rune|enchant|implicit|desecrated|crafted|fractured|mutated|scourge)\)$/;
const HEADER = /^\{ (?<kind>[^"—(]*?)\s*(?:"(?<name>[^"]*)")?\s*(?:\((?:Tier|Rank): (?<tier>\d+)\))?\s*(?:—.*)?\}$/;
const EXPLICIT = ['explicit', 'fractured', 'crafted', 'desecrated'];
const CATEGORY = {
  'Claws': 'weapon.claw', 'Daggers': 'weapon.dagger', 'One Hand Swords': 'weapon.onesword', 'One Hand Axes': 'weapon.oneaxe',
  'One Hand Maces': 'weapon.onemace', 'Spears': 'weapon.spear', 'Flails': 'weapon.flail', 'Two Hand Swords': 'weapon.twosword',
  'Two Hand Axes': 'weapon.twoaxe', 'Two Hand Maces': 'weapon.twomace', 'Quarterstaves': 'weapon.warstaff', 'Talismans': 'weapon.talisman',
  'Bows': 'weapon.bow', 'Crossbows': 'weapon.crossbow', 'Wands': 'weapon.wand', 'Sceptres': 'weapon.sceptre', 'Staves': 'weapon.staff',
  'Fishing Rods': 'weapon.rod', 'Traps': 'weapon.trap', 'Helmets': 'armour.helmet', 'Body Armours': 'armour.chest', 'Gloves': 'armour.gloves',
  'Boots': 'armour.boots', 'Quivers': 'armour.quiver', 'Shields': 'armour.shield', 'Tower Shields': 'armour.towershield', 'Targes': 'armour.targe',
  'Crest Shields': 'armour.crestshield', 'Foci': 'armour.focus', 'Bucklers': 'armour.buckler', 'Amulets': 'accessory.amulet',
  'Belts': 'accessory.belt', 'Rings': 'accessory.ring', 'Jewels': 'jewel', 'Life Flasks': 'flask.life', 'Mana Flasks': 'flask.mana',
  'Charms': 'flask.charm', 'Waystones': 'map.waystone', 'Tablet': 'map.tablet', 'Tablets': 'map.tablet', 'Relics': 'sanctum.relic'};
const BY_BASE = /^(jewel|flask|map|sanctum)/;
const GEAR = /^(armour|accessory|weapon)/;
const DEFENCES = {'Armour': 'ar', 'Evasion Rating': 'ev', 'Evasion': 'ev', 'Energy Shield': 'es', 'Runic Ward': 'ward'};
const PROP = {dps: 'DPS gesamt', pdps: 'Physische DPS', edps: 'Elementare DPS', ar: 'Rüstung', ev: 'Ausweichen', es: 'Energieschild',
  ward: 'Runic Ward', spirit: 'Spirit', block: 'Blockchance'};
const LOCAL_ARMOUR = /armour|evasion|energy shield|block chance|ward/i;
const LOCAL_DEFENCE = /^(?:# to (?:armour|evasion rating|maximum energy shield|maximum runic ward)|#% increased (?:armour|evasion|energy shield|runic ward|block chance)[\w, ]*)$/i;
const LOCAL_DAMAGE = /^(?:adds # to # (?:physical|fire|cold|lightning|chaos) damage|#% increased (?:physical damage|attack speed))$/i;
const RESIST = /^#% to (.+?) resistances?$/i;
const MINOR = /light radius|attribute requirements|stun threshold|life regeneration|mana regeneration|thorns|per enemy killed|accuracy rating|duration of (?:bleeding|poison|ignite)|freeze threshold|ailment threshold|flask charges|stun duration/i;
const LEVELS = /^\+?[\d.]+ to level of all .*skill/i;
const KEY = /^\+?[\d.]+ to level of all .*skill|^[\d.]+% increased movement speed$|^\+?[\d.]+ to spirit$|^(?!.*(?:forking|minions)).*\bfire\b.* additional (?:arrow|projectile)/i;
const SUFFIX = / \((Local|Global|Charm|Gold Piles|Jewel|Flask|Jewellery|Armour|Weapons|Tablets)\)$/;

const esc = s => s.replace(/[\\^$.*+?()[\]{}|\/]/g, '\\$&');
const word = (s, flags) => new RegExp('(?<![\\p{L}\\p{N}_])' + esc(s) + '(?![\\p{L}\\p{N}_])', 'u' + (flags || ''));
const key = s => s.replace(/\+(?=[#\d])/g, '').replace(new RegExp(NUM, 'g'), '#').replace(/\s+/g, ' ').replace(/(?<!\S)-#/g, '#').trim().toLowerCase();
const canon = s => s.replace(/\+(?=[#\d])/g, '').replace(/\s+/g, ' ').trim().toLowerCase()
  .replace(/\ban additional\b/g, '1 additional').replace(/(?<=[a-z]{2})(?:(?<=x|h)es|(?<!s)s)\b/g, '');
const sum = a => a.reduce((x, y) => x + y, 0);
const int = s => { const m = /-?\d+/.exec((s || '').replace(/,/g, '')); return m ? parseInt(m[0], 10) : 0; };
const round = (v, n) => { const f = 10 ** n; return Math.round((v + Number.EPSILON * Math.sign(v)) * f) / f; };
const cmp = (a, b) => { for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] < b[i] ? -1 : 1; return 0; };
class ParseError extends Error {}

/* ---------- Stats der Trade-Seite ---------- */
class StatIndex {
  constructor(list) {                               // [[Gruppe, id, Text], ...]
    this.byKey = new Map();
    for (const [group, id, full] of list) {
      const m = SUFFIX.exec(full), c = canon(m ? full.slice(0, m.index) : full), k = key(c);
      if (!this.byKey.has(k)) this.byKey.set(k, []);
      this.byKey.get(k).push({group, id, c, suffix: m ? m[1] : ''});
    }
  }
  static regex(c) { return new RegExp('^' + esc(c).replace(/#/g, '(' + NUM + ')') + '$'); }
  exact(text) {
    const c = canon(text), list = this.byKey.get(key(c)) || [];
    for (const which of ['strict', 'loose']) {
      const hits = [];
      for (const e of list) {
        e[which] = e[which] || StatIndex.regex(which === 'strict' ? e.c : e.c.replace(/(?<![\d.#])1(?![\d.%])/g, '#'));
        const m = e[which].exec(c);
        if (m) hits.push({group: e.group, id: e.id, suffix: e.suffix, nums: m.slice(1).map(Number)});
      }
      if (hits.length) return hits;
    }
    return [];
  }
  match(text) {
    let hits = this.exact(text);
    if (hits.length) return [hits, false];
    for (const [a, b] of [['reduced', 'increased'], ['increased', 'reduced'], ['less', 'more'], ['more', 'less'], ['slower', 'faster'], ['faster', 'slower']]) {
      const r = new RegExp('\\b' + a + '\\b');
      if (r.test(text) && (hits = this.exact(text.replace(r, b))).length) return [hits, true];
    }
    const m = /^(\d+)% chance to (\w+) on hit$/i.exec(text);
    if (m && (hits = this.exact(m[2] + 's on Hit')).length) return [hits.map(h => ({...h, nums: [Number(m[1])]})), false];
    return [[], false];
  }
}

/* ---------- Deutscher Spielclient ---------- */
const TOKEN = new RegExp('(?<![\\p{L}\\p{N}_.])(' + NUM + ')(\\([^()]*\\d[^()]*\\))?', 'gu');
const SLOT = new RegExp(NUM + '|[+-]?#', 'g');
const RANGE = /(?<=\d)\([^()]*\d[^()]*\)/g;
const RARITY = {'Normal': 'Normal', 'Magisch': 'Magic', 'Selten': 'Rare', 'Einzigartig': 'Unique', 'Gemme': 'Gem', 'Währung': 'Currency'};
const PROPS = {'Gegenstandsstufe': 'Item Level', 'Qualität': 'Quality', 'Rüstung': 'Armour', 'Ausweichwert': 'Evasion Rating',
  'Energieschild': 'Energy Shield', 'Runenschutz': 'Runic Ward', 'Blockchance': 'Block Chance', 'Wille': 'Spirit',
  'Physischer Schaden': 'Physical Damage', 'Elementarschaden': 'Elemental Damage', 'Feuerschaden': 'Fire Damage', 'Kälteschaden': 'Cold Damage',
  'Blitzschaden': 'Lightning Damage', 'Chaosschaden': 'Chaos Damage', 'Kritische Trefferchance': 'Critical Hit Chance',
  'Angriffe pro Sekunde': 'Attacks per Second', 'Nachladezeit': 'Reload Time', 'Stapelgröße': 'Stack Size', 'Fassungen': 'Sockets',
  'Stufe': 'Level', 'Erfordert': 'Requires', 'Anforderungen': 'Requirements', 'Wegsteinlevel': 'Waystone Tier'};
const FLAGS = {'Verderbt': 'Corrupted', 'Doppelt verderbt': 'Twice Corrupted', 'Gespiegelt': 'Mirrored'};
const KINDS = [['brüchig', 'Fractured '], ['entweiht', 'Desecrated '], ['angefertigt', 'Crafted '], ['verderbnis', 'Corruption Enchant '],
  ['verstärkung', 'Enchant '], ['implizit', 'Implicit ']];
const TAGS = {'Rune': 'rune', 'Verstärkung': 'enchant', 'Verzauberung': 'enchant', 'implizit': 'implicit', 'Implizit': 'implicit',
  'brüchig': 'fractured', 'angefertigt': 'crafted', 'entweiht': 'desecrated'};
const DE_HEADER = /^\{ ?(?<kind>[^"(—–]*?)\s*(?:"(?<name>[^"]*)")?\s*(?:\((?:Level|Rang|Stufe): (?<tier>\d+)\))?\s*(?:[—–].*)?\}$/;
const DE_TAG = new RegExp(' \\((rune|added rune|enchant|implicit|desecrated|crafted|fractured|mutated|scourge|' + Object.keys(TAGS).join('|') + ')\\)$');
const FLIP = [['increased', 'reduced'], ['more', 'less'], ['faster', 'slower']];
const isGerman = t => t.trimStart().startsWith('Gegenstandsklasse:');
const deKey = s => s.replace(SLOT, '#').replace(/\s+/g, ' ').trim().toLowerCase();
const split = t => t.replace(/\r\n/g, '\n').trim().split(/\n-{8}(?=\n|$)/);

class German {
  constructor(d) {
    Object.assign(this, {items: d.items, uniques: d.uniques, classes: d.classes, stats: new Map(), local: {}});
    for (const [de, en] of Object.entries(d.items)) this.local[en] = de;
    Object.assign(this.local, d.also);
    this.long = Object.keys(d.items).filter(n => own(d.classes, d.items[n])).sort((a, b) => b.length - a.length);
    for (const [de, en, neg, value] of d.stats) {
      const slots = (de.match(SLOT) || []).map(s => s.endsWith('#') ? null : Number(s)), k = deKey(de);
      if (!this.stats.has(k)) this.stats.set(k, []);
      this.stats.get(k).push([slots, en, neg, value]);
    }
  }
  name(en) { return own(this.local, en) || en; }
  stat(text) {
    const tokens = [...text.matchAll(TOKEN)], plain = text.replace(TOKEN, '$1');
    let best = null;
    for (const [slots, en, neg, value] of this.stats.get(deKey(plain)) || []) {
      if (slots.length !== tokens.length || slots.some((s, i) => s !== null && s !== Number(tokens[i][1]))) continue;
      const exact = slots.filter(s => s !== null).length;
      if (!best || exact > best.exact) best = {exact, slots, en, neg, value};
    }
    if (!best) return null;
    let en = best.en;
    const fill = tokens.filter((t, i) => best.slots[i] === null).map(t => t[0]), holes = en.split('#').length - 1;
    if (fill.length < holes && best.value !== null) fill.push(String(best.value));
    if (fill.length < holes) return null;
    if (best.neg) {
      const f = FLIP.find(([a]) => new RegExp('\\b' + a + '\\b').test(en));
      if (f) en = en.replace(new RegExp('\\b' + f[0] + '\\b'), f[1]);
      else if (fill.length) fill[0] = fill[0].replace(/^\+?(?=\d)/, '-');
    }
    let n = 0;
    return en.replace(/\+?#/g, m => m[0] === '+' ? fill[n++].replace(/^(?=\d)/, '+') : fill[n++]);
  }
  block(lines, shown) {
    const out = [];
    for (let i = 0; i < lines.length;) {
      let n = Math.min(lines.length - i, 5);
      for (; n > 0; n--) {
        let tag = '', free = '';
        const chunk = lines.slice(i, i + n).map(line => {
          line = line.replace(/ [—–] Nicht skalierbarer Wert/g, '');
          if (OPEN.test(line)) { free = '(...)'; line = line.replace(OPEN, ''); }
          for (let m; (m = DE_TAG.exec(line)); line = line.slice(0, m.index)) tag = TAGS[m[1]] || m[1];
          return line.replace(/(?<=\d),(?=\d{3}(?!\d))/g, '').replace(/(?<=\d),(?=\d)/g, '.');
        }).join('\n');
        const en = this.stat(chunk);
        if (en) {
          shown[en.replace(RANGE, '')] = chunk.replace(RANGE, '');
          out.push(...en.split('\n').map(l => l + free + (tag ? ` (${tag})` : '')));
          break;
        }
      }
      if (!n) out.push(lines[i]);
      i += n || 1;
    }
    return out;
  }
  base(line) {
    if (own(this.items, line)) return [this.items[line], line];
    line = line.replace(/ \(hochwertig\)$/, '').replace(/^Außergewöhnliche[rsnm]? /, '');
    if (own(this.items, line)) return [this.items[line], line];
    const low = line.toLowerCase(), b = this.long.find(b => low.includes(b.toLowerCase()) && word(b, 'i').test(line));
    return b ? [this.items[b], b] : [null, line];
  }
  translate(text) {
    const shown = {}, sections = split(text).map(s => s.replace(/^\n+|\n+$/g, '').split('\n'));
    let rarity = '', cls = '';
    const names = [];
    for (const line of sections[0].map(l => l.trim())) {
      if (line.startsWith('Gegenstandsklasse:')) cls = line.slice(18).trim();
      else if (line.startsWith('Seltenheit:')) { rarity = line.slice(11).trim(); rarity = RARITY[rarity] || rarity; }
      else if (line && !line.startsWith('Du kannst diesen Gegenstand nicht')) names.push(line);
    }
    let [base, baseDe] = names.length ? this.base(names[names.length - 1]) : [null, ''];
    const en = [];
    if (names.length > 1) {
      let unique = names[0], bases = [];
      const same = rarity === 'Unique' && own(this.uniques, names[0]);
      if (same) [unique, bases] = same.find(u => u[1].includes(base) || u[1].some(b => this.name(b) === baseDe)) || same[0];
      en.push(unique);
      if (!bases.includes(base)) base = bases.find(b => this.name(b) === baseDe) || base;
    } else if (base && rarity === 'Magic') en.push(names[0]);
    en.push(base || baseDe);
    const out = [[`Item Class: ${own(this.classes, base) || (rarity === 'Gem' ? 'Skill Gems' : cls)}`, `Rarity: ${rarity}`, ...en]];
    let mods = false;
    for (const sec of sections.slice(1)) {
      let lines = [], block = [];
      for (let line of sec.map(l => l.trimEnd())) {
        const h = DE_HEADER.exec(line), p = /^([A-ZÄÖÜ][\wäöüß ]+): ?(.*)$/.exec(line);
        if (own(FLAGS, line)) line = FLAGS[line];
        else if (/^Nicht identifiziert(?: \(.*\))?$/.test(line)) line = 'Unidentified';
        else if (h) {
          const g = h.groups, k = KINDS.find(([w]) => g.kind.toLowerCase().includes(w));
          line = '{ ' + (k ? k[1] : '') + 'Modifier' + (g.name ? ` "${g.name}"` : '') + (g.tier ? ` (Tier: ${g.tier})` : '') + ' }';
        } else if (!mods && p && own(PROPS, p[1])) {
          line = `${PROPS[p[1]]}: ${p[2].replace(/(?<=\d)[.,](?=\d{3}(?!\d))/g, '').replace(/(?<=[0-9]),(?=[0-9])/g, '.')}`;
        } else if (mods && line && !/^\(.*\)$/.test(line)) { block.push(line); continue; }
        lines.push(...this.block(block, shown), line);
        block = [];
      }
      out.push(lines.concat(this.block(block, shown)));
      mods = mods || sec.some(l => l.startsWith('Gegenstandsstufe:'));
    }
    return {text: out.map(s => s.join('\n')).join('\n--------\n'), shown, name: names[0] || '', base: baseDe};
  }
}
function own(o, k) { return k !== null && k !== undefined && Object.prototype.hasOwnProperty.call(o, k) ? o[k] : undefined; }

/* ---------- Item ---------- */
class Parser {
  constructor(data) {
    this.stats = new StatIndex(data.stats);
    this.bases = new Set(data.bases);
    this.long = [...data.bases].sort((a, b) => b.length - a.length);
    this.german = null;                             // wird erst bei einem deutschen Item geladen
  }
  parse(raw) {
    let text = raw.replace(/\r\n/g, '\n').trim(), de = null;
    if (isGerman(text)) { de = this.german.translate(text); text = de.text; }
    if (!text.startsWith('Item Class:')) throw new ParseError('noitem');
    const it = {cls: '', rarity: '', name: '', base: '', category: '', ilvl: 0, quality: 0, corrupted: false, unidentified: false,
      gemLevel: 0, gemSockets: 0, mods: [], unknown: [], shownName: de ? de.name : '', shownBase: de ? de.base : ''};
    this.shown = de ? de.shown : {};
    const sections = split(text).map(s => s.replace(/^\n+|\n+$/g, '').split('\n').map(l => l.trimEnd())), head = sections[0].filter(Boolean), names = [];
    it.cls = head[0].slice(11).trim();
    for (const line of head.slice(1)) {
      if (line.startsWith('Rarity:')) it.rarity = line.slice(7).trim();
      else if (!line.startsWith('You cannot use')) names.push(line);
    }
    if (!names.length) throw new ParseError('noname');
    it.category = own(CATEGORY, it.cls) || '';
    const rest = sections.slice(1), flat = rest.flat(), props = {};
    it.unidentified = flat.includes('Unidentified');
    it.corrupted = flat.includes('Corrupted') || flat.includes('Twice Corrupted');
    this.names(it, names);
    for (const line of flat) {
      const m = /^([A-Z][A-Za-z ]+): (.+)$/.exec(line);
      if (m && !own(props, m[1])) props[m[1]] = m[2];
    }
    it.ilvl = int(props['Item Level']);
    it.quality = int(props['Quality']);
    if (it.cls.includes('Gem') || it.rarity === 'Gem') {
      it.gemLevel = int(props['Level']);
      it.gemSockets = (props['Sockets'] || '').split('G').length - 1;
    } else if (it.category) {
      this.mods(it, rest);
      this.properties(it, props);
      this.resistances(it);
      this.defaults(it);
    }
    return it;
  }
  names(it, names) {
    if (names.length >= 2) [it.name, it.base] = names;
    else it.base = names[0];
    if (it.rarity === 'Currency' || this.bases.has(it.base)) return;
    it.base = it.base.replace(/^(Superior|Exceptional) /, '');
    if (this.bases.has(it.base)) return;
    const b = this.long.find(b => it.base.includes(b) && word(b).test(it.base));
    if (b) { it.name = it.name || it.base; it.base = b; }
  }
  mods(it, sections) {
    let after = false;
    for (const sec of sections) {
      if (sec.some(l => l.startsWith('Item Level:'))) { after = true; continue; }
      if (!after || !sec.some(Boolean)) continue;
      const header = sec.some(l => HEADER.test(l)), certain = header || sec.some(l => TAG.test(l));
      let kind = 'explicit', tier = null, block = [];
      for (const line of [...sec, null]) {
        const h = line ? HEADER.exec(line) : null;
        if (line === null || h) {
          this.block(it, block, kind, tier, certain, header);
          block = [];
          if (h) {
            const k = [['Fractured', 'fractured'], ['Desecrated', 'desecrated'], ['Crafted', 'crafted'], ['Corrupt', 'enchant'],
              ['Enchant', 'enchant'], ['Implicit', 'implicit']].find(([w]) => h.groups.kind.includes(w));
            kind = k ? k[1] : 'explicit';
            tier = h.groups.tier ? parseInt(h.groups.tier, 10) : null;
          }
        } else if (line && !/^\(.*\)$/.test(line)) block.push(line);
      }
    }
  }
  block(it, lines, kind, tier, certain, advanced) {
    for (let i = 0; i < lines.length;) {
      let n = Math.min(lines.length - i, 5);
      for (; n > 0; n--) {
        const part = lines.slice(i, i + n);
        let k = kind;
        const text = part.map(line => {
          line = line.replace(/ — Unscalable Value/g, '').replace(OPEN, '');
          for (let m; (m = TAG.exec(line)); line = line.slice(0, m.index)) k = {'added rune': 'rune', mutated: 'explicit', scourge: 'explicit'}[m[1]] || m[1];
          return line.replace(ROLL, '').replace(/(?<=\d),(?=\d{3})/g, '');
        }).join('\n');
        if (this.add(it, text, k, tier)) {
          const last = it.mods[it.mods.length - 1];
          if (advanced && !part.some(l => l.search(ROLL) >= 0 || OPEN.test(l))) last.fixed = true;
          if (advanced) this.roll(last, part.join(' '));
          break;
        }
      }
      if (!n && certain && !/^(?:Forged by|Geschmiedet) .*Aldur/.test(lines[i])) it.unknown.push(lines[i]);
      i += n || 1;
    }
  }
  roll(mod, text) {
    const spots = [], ranges = [];
    for (const m of text.matchAll(/([+-]?\d[\d.,]*)\(([+-]?[\d.]+)[-–—]([+-]?[\d.]+)\)/g)) {
      const lo = Number(m[2]), hi = Number(m[3]);
      if (hi !== lo) { spots.push(Math.min(1, Math.max(0, (Number(m[1].replace(/,/g, '')) - lo) / (hi - lo)))); ranges.push(`${m[2]}–${m[3]}`); }
    }
    if (spots.length) { mod.roll = sum(spots) / spots.length; mod.range = ranges.join(' / '); }
  }
  add(it, text, kind, tier) {
    if (text.startsWith('Grants Skill:')) kind = 'skill';
    const [hits, inverted] = this.stats.match(text);
    if (!hits.length) return false;
    const groups = new Set(hits.map(h => h.group));
    const chosen = groups.has(kind) ? kind : ['explicit', 'implicit', 'enchant', 'rune', 'sanctum', 'skill', 'desecrated', 'fractured', 'crafted'].find(g => groups.has(g));
    if (!chosen) return false;
    let mine = hits.filter(h => h.group === chosen);
    if (new Set(mine.map(h => h.suffix)).size > 1) {
      const of = it.category.split('.')[0], local = of === 'weapon' || of === 'armour' && LOCAL_ARMOUR.test(key(text));
      const fits = {weapon: 'Weapons', armour: 'Armour', accessory: 'Jewellery', jewel: 'Jewel', map: 'Tablets'}[of];
      for (const want of [...(local ? ['Local'] : []), fits, '', 'Global']) {
        const pick = mine.filter(h => h.suffix === want);
        if (pick.length) { mine = pick; break; }
      }
    }
    let ids = mine.map(h => h.id);
    if (EXPLICIT.includes(chosen)) {
      const known = new Set(hits.map(h => h.id));
      ids = ids.map(i => { const e = 'explicit.' + i.slice(i.indexOf('.') + 1); return known.has(e) ? e : i; });
    }
    ids = [...new Set(ids)];
    const nums = mine[0].nums;
    let value = nums.length ? sum(nums) / nums.length : null;
    if (inverted && value !== null) value = -value;
    const shown = own(this.shown, text) || '';
    for (const m of it.mods) {
      if (m.ids.length && m.ids[0] === ids[0] && value !== null && m.value !== null) {
        m.value += value;
        m.text = Parser.merge(m.text, text);
        if (m.shown && shown) m.shown = Parser.merge(m.shown, shown);
        m.tier = null;
        return true;
      }
    }
    it.mods.push({text, kind, value, ids, tier, enabled: true, lower: inverted && text.toLowerCase().includes('reduced'), minor: MINOR.test(text),
      note: '', prop: '', shown, fixed: false, key: false, roll: null, range: ''});
    return true;
  }
  static merge(a, b) {
    const nb = b.match(new RegExp(NUM, 'g')) || [];
    let i = 0;
    return a.replace(new RegExp(NUM, 'g'), m => (m[0] === '+' ? '+' : '') + Number((Number(m) + Number(nb[i++] || 0)).toPrecision(6)));
  }
  properties(it, props) {
    const rng = s => sum([...(s || '').replace(/,/g, '').matchAll(/(\d+)-(\d+)/g)].map(m => (Number(m[1]) + Number(m[2])) / 2));
    let found = [], info = [];
    const q = it.corrupted ? 1 : (1 + Math.max(it.quality, 20) / 100) / (1 + it.quality / 100);
    if (it.category.startsWith('weapon') && props['Attacks per Second']) {
      const aps = Number(/[\d.]+/.exec(props['Attacks per Second'])[0]), phys = rng(props['Physical Damage']) * aps * q;
      const ele = sum(['Elemental Damage', 'Fire Damage', 'Cold Damage', 'Lightning Damage'].map(p => rng(props[p]))) * aps;
      const chaos = rng(props['Chaos Damage']) * aps, total = phys + ele + chaos;
      const main = Math.max(phys, ele) < total * 0.75 ? 'dps' : phys >= ele ? 'pdps' : 'edps';
      found = [['dps', total], ['pdps', phys], ['edps', ele]].filter(x => x[1]);
      if ([phys, ele, chaos].filter(x => !x).length === 2) found = found.filter(x => x[0] === main);
      info = found.map(x => x[0]).filter(k => k !== main);
    }
    if (it.category.startsWith('armour')) {
      for (const [name, id] of Object.entries(DEFENCES)) { const v = int(props[name]); if (v) found.push([id, v * q]); }
    }
    const spirit = int(props['Spirit']);
    if (spirit) found.push(['spirit', spirit]);
    const has = (...l) => found.some(x => l.includes(x[0])), dmg = has('dps', 'pdps', 'edps'), def = has('ar', 'ev', 'es', 'ward');
    for (const m of it.mods) {
      const k = key(m.text);
      if (m.kind === 'implicit') continue;
      if (dmg && LOCAL_DAMAGE.test(k)) { m.enabled = false; m.note = 'in DPS enthalten'; }
      else if (def && LOCAL_DEFENCE.test(k)) { m.enabled = false; m.note = 'in Abwehrwert enthalten'; }
      else if (has('spirit') && k === '#% increased spirit') { m.enabled = false; m.note = 'in Spirit enthalten'; }
    }
    if (!['Unique', 'Normal'].includes(it.rarity) || dmg || def) {
      it.mods.unshift(...found.map(([p, v]) => ({text: PROP[p], kind: 'prop', value: round(v, 1), ids: [], tier: null, enabled: it.rarity !== 'Normal' && !info.includes(p),
        lower: false, minor: false, note: '', prop: p, shown: '', fixed: false, key: false, roll: null, range: ''})));
    }
  }
  resistances(it) {
    if (it.rarity === 'Unique' || !GEAR.test(it.category)) return;
    let total = 0;
    const parts = [];
    for (const m of it.mods) {
      const r = RESIST.exec(key(m.text));
      if (!r || m.value === null) continue;
      const n = r[1] === 'all elemental' ? 3 : ['fire', 'cold', 'lightning'].filter(e => r[1].includes(e)).length;
      if (n && !r[1].includes('maximum')) { total += m.value * n; parts.push([m, r[1].includes('chaos')]); }
    }
    if (!parts.length || total <= 0) return;
    for (const [m, chaos] of parts) { if (!chaos) m.enabled = false; m.note = 'in Summe Ele-Res enthalten'; }
    it.mods.splice(it.mods.indexOf(parts[0][0]), 0, {text: 'Summe Elementarwiderstände', kind: 'pseudo', value: total, ids: ['pseudo.pseudo_total_elemental_resistance'],
      tier: null, enabled: true, lower: false, minor: false, note: '', prop: '', shown: '', fixed: false, key: false, roll: null, range: ''});
  }
  defaults(it) {
    const gear = !['Unique', 'Normal'].includes(it.rarity) && GEAR.test(it.category);
    for (const m of it.mods) {
      m.key = gear && EXPLICIT.includes(m.kind) && KEY.test(m.text);
      if (it.rarity === 'Unique' && m.fixed && m.kind === 'explicit') { m.enabled = false; m.note = 'fester Wert'; }
      else if (m.text.startsWith('Allocates ')) { m.enabled = false; m.note = 'Salbung, austauschbar'; }
      else if (['rune', 'skill'].includes(m.kind) || m.kind === 'implicit' && it.rarity !== 'Normal') {
        m.enabled = false;
        m.note = m.note || {rune: 'Rune, austauschbar', skill: 'Skill der Basis'}[m.kind] || 'Basiswert';
      }
    }
  }
}

/* ---------- Suche ---------- */
/* Grenze nach Abschlag (0.1 = 10 %). Skill-Level bekommen keinen: eins weniger ist eine andere Preisklasse. */
function bound(m, discount) {
  if (m.value === null) return null;
  if (m.key && LEVELS.test(m.text)) return m.value;
  const v = m.lower ? m.value * (1 - discount) : m.value - Math.abs(m.value) * discount;
  return Math.abs(m.value) >= 10 && Number.isInteger(m.value) ? Math.trunc(round(v, 9)) : round(v, 2);
}
/* mods: [{m, min, max, must}], need: so viele der Werte ohne Pflicht müssen passen */
function buildQuery(it, mods, need, opts) {
  const type = {}, misc = {}, equip = {}, q = {status: {option: opts.status || 'securable'}, stats: []};
  if (it.rarity === 'Unique') {
    q.type = it.base;
    if (it.name) q.name = it.name;
    type.rarity = {option: 'unique'};
  } else if (it.gemLevel || !it.category) {
    q.type = it.base;
    if (it.gemLevel) misc.gem_level = {min: it.gemLevel};
    if (it.gemLevel && it.gemSockets > 2) misc.gem_sockets = {min: it.gemSockets};
  } else {
    if (it.base && (it.exact || opts.baseOnly || it.rarity === 'Normal' || BY_BASE.test(it.category))) q.type = it.base;
    else type.category = {option: it.category};
    type.rarity = {option: it.rarity === 'Normal' ? 'normal' : 'nonunique'};
    if (it.rarity === 'Normal' && it.ilvl >= 75) type.ilvl = {min: it.ilvl};
  }
  if (!it.corrupted) misc.corrupted = {option: 'false'};
  if (it.unidentified) misc.identified = {option: 'false'};
  const free = [], must = [];
  for (const {m, min, max, must: fixed} of mods) {
    const r = {};
    if (min !== null && min !== undefined) r.min = min;
    if (max !== null && max !== undefined) r.max = max;
    if (m.kind === 'prop') equip[m.prop] = r;
    else (fixed ? must : free).push(m.ids.map(id => Object.keys(r).length ? {id, value: r} : {id}));
  }
  for (const s of must) q.stats.push({type: 'count', value: {min: 1}, filters: s});
  if (free.length && need > 0) q.stats.push({type: 'count', value: {min: Math.min(need, free.length)}, filters: free.flat()});
  if (!q.stats.length) q.stats.push({type: 'and', filters: []});
  q.filters = {trade_filters: {filters: {collapse: {option: 'true'}}}};
  for (const [n, f] of [['type_filters', type], ['misc_filters', misc], ['equipment_filters', equip]]) if (Object.keys(f).length) q.filters[n] = {filters: f};
  return q;
}
/* Umfang, wie ihn die Trade-Seite berechnet (gemessen). Ohne Anmeldung sind rund 100 erlaubt. */
function cost(q) {
  const f = q.filters;
  return 50 + 5 * sum(q.stats.map(s => s.filters.length + 1)) + (f.misc_filters ? 10 : 0) + 10 * Object.keys((f.equipment_filters || {filters: {}}).filters).length;
}
const spare = q => q.filters.type_filters && q.filters.type_filters.filters.category && q.filters.misc_filters ? 10 : 0;
const fits = q => cost(q) <= 95 + spare(q);
/* Lässt sich der Filter „nicht korrumpiert“ einsparen, passt die Suche auch ohne Anmeldung. */
function trim(q) {
  if (cost(q) > 95 && spare(q)) delete q.filters.misc_filters;
  return q;
}
/* Suche nach Items mit ähnlichem Hauptwert (DPS oder höchster Abwehrwert), wie im Programm höchstens das 1,35-Fache.
   Bei Waffen darf die Hälfte der übrigen Werte fehlen, bei Rüstungen nur einer mehr, denn dort machen sie den Preis. */
const NEAR = 1.35, DPS = ['dps', 'pdps', 'edps'], DEFENCE = ['ar', 'ev', 'es', 'ward'];
function similar(it, rows, need) {
  if (it.rarity === 'Unique') return null;
  const main = rows.filter(r => r.m.kind === 'prop' && r.m.value > 0 && [...DPS, ...DEFENCE].includes(r.m.prop)).reduce((a, r) => !a || r.m.value > a.m.value ? r : a, null);
  if (!main || main.max !== null && main.max !== undefined) return null;       // eigene Obergrenze gilt
  const max = round(main.m.value * NEAR, 1), free = rows.filter(r => r.m.kind !== 'prop' && !r.must).length, weapon = DPS.includes(main.m.prop);
  if (main.min > max) return null;
  return {rows: rows.map(r => r === main ? {...r, max} : r), need: free ? Math.max(1, Math.min(need - 1, weapon ? Math.ceil(free / 2) : free)) : 0, free, main, max};
}
const row = m => ({m, min: 0, max: null, must: m.key});
function slim(it, mods, baseOnly) {
  mods = [...mods];
  const props = mods.filter(m => m.kind === 'prop'), main = props.reduce((a, b) => !a || (b.value || 0) > (a.value || 0) ? b : a, null);
  const roll = m => m.roll === null ? 0.5 : m.roll;
  const worth = it.rarity === 'Unique' ? m => [+(m.kind !== 'prop'), roll(m), +!m.minor]
    : m => [+m.key, +(m === main), +(m.kind !== 'prop'), +!m.minor, -(m.tier || 5), roll(m)];
  while (mods.length > 1 && !fits(buildQuery(it, mods.map(row), mods.length, {baseOnly}))) {
    let low = mods.length - 1;
    for (let i = low - 1; i >= 0; i--) if (cmp(worth(mods[i]), worth(mods[low])) < 0) low = i;
    mods.splice(low, 1);
  }
  return mods;
}
/* Vorauswahl wie im Programm: welche Werte, und wie viele davon (ohne Pflichtwerte) passen müssen. */
function preset(it, baseOnly) {
  const chosen = it.mods.filter(m => m.enabled), act = slim(it, chosen, baseOnly), cut = act.length < chosen.length;
  let use = act, free = act.filter(m => m.kind !== 'prop' && !m.key).length, need = free;
  if (it.rarity === 'Unique') { if (cut) need = Math.ceil(free / 2); }
  else {
    const major = act.filter(m => !m.minor), n = major.filter(m => m.kind !== 'prop').length;
    if (n >= 5) { use = major; free = major.filter(m => m.kind !== 'prop' && !m.key).length; need = free - (free > 1 ? 1 : 0); }
  }
  return {use, need, cut};
}
const link = (league, q) => 'https://www.pathofexile.com/trade2/search/poe2/' + encodeURIComponent(league) + '?q='
  + encodeURIComponent(JSON.stringify({query: q, sort: {price: 'asc'}}));

const api = {Parser, German, ParseError, isGerman, bound, buildQuery, trim, cost, fits, preset, similar, link};
if (typeof module === 'object' && module.exports) module.exports = api; else root.PoE2Item = api;
})(typeof self === 'undefined' ? this : self);
