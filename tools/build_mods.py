"""Auswahlliste für „Item zusammenstellen“: welche Modifier auf welcher Itemart möglich sind.
python tools/build_mods.py <Ordner mit mods.json, mods_by_base.json, base_items.json von https://repoe-fork.github.io/poe2/ (.min.json)>
    <Ordner mit den .lua-Dateien aus src/Data/Uniques von PathOfBuildingCommunity/PathOfBuilding-PoE2>
Nach größeren Patches neu laden und ausführen, danach tools/build_web.py."""
import collections, json, re, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); sys.stdout.reconfigure(encoding="utf8")
from pricecheck.item import CATEGORY, Item, Parser
D = Path(sys.argv[1]); load = lambda p: json.loads(Path(p).read_text("utf8")); seed = lambda n: load(R / "pricecheck/seed" / f"{n}.json")
MODS, BY, BASES = (load(D / f"{n}.json") for n in ("mods", "mods_by_base", "base_items"))
P = Parser(seed("stats"), seed("items")); DE = seed("de")
de_base = {}
for de, en in DE["items"].items(): de_base.setdefault(en, de)
CLASSES = [("Rings", "Ringe"), ("Amulets", "Amulette"), ("Belts", "Gürtel"), ("Gloves", "Handschuhe"), ("Boots", "Stiefel"), ("Helmets", "Helme"),
    ("Body Armours", "Körperrüstungen"), ("Tower Shields", "Turmschilde"), ("Crest Shields", "Wappenschilde"), ("Targes", "Tartschen"), ("Bucklers", "Faustschilde"), ("Foci", "Fokusse"),
    ("Quivers", "Köcher"), ("Bows", "Bögen"), ("Crossbows", "Armbrüste"), ("Quarterstaves", "Kampfstäbe"), ("Spears", "Speere"),
    ("One Hand Maces", "Einhandstreitkolben"), ("Two Hand Maces", "Zweihandstreitkolben"), ("One Hand Swords", "Einhandschwerter"), ("Two Hand Swords", "Zweihandschwerter"),
    ("One Hand Axes", "Einhandäxte"), ("Two Hand Axes", "Zweihandäxte"), ("Claws", "Klauen"), ("Daggers", "Dolche"), ("Flails", "Flegel"), ("Talismans", "Talismane"),
    ("Wands", "Zauberstäbe"), ("Staves", "Stäbe"), ("Sceptres", "Zepter"), ("Traps", "Fallen"), ("Jewels", "Juwelen"), ("Tablet", "Tafeln"), ("Waystones", "Wegsteine"),
    ("Charms", "Phiolen"), ("Life Flasks", "Lebensfläschchen"), ("Mana Flasks", "Manafläschchen"), ("Relics", "Relikte")]
ARMOUR = {"str": ("Armour", "Rüstung", ["ar"]), "dex": ("Evasion", "Ausweichen", ["ev"]), "int": ("Energy Shield", "Energieschild", ["es"]),
    "str_dex": ("Armour and Evasion", "Rüstung und Ausweichen", ["ar", "ev"]), "str_int": ("Armour and Energy Shield", "Rüstung und Energieschild", ["ar", "es"]),
    "dex_int": ("Evasion and Energy Shield", "Ausweichen und Energieschild", ["ev", "es"]), "str_dex_int": ("Armour, Evasion and Energy Shield", "Rüstung, Ausweichen und Energieschild", ["ar", "ev", "es"])}
NUM = re.compile(r"\((-?[\d.]+)-(-?[\d.]+)\)"); norm = lambda s: re.sub(r"\s+", " ", re.sub(r"[+-]?\d+(?:\.\d+)?|[+-]?#", "#", s)).strip().lower()
german = collections.defaultdict(dict)
for de, en, neg, value in DE["stats"]: german[norm(en)].setdefault((bool(neg), value is not None), de)
lost = collections.Counter()

def stat(text, cat, kind):
    """-> (Text mit #, deutscher Text, Kennungen, kleinster Wert, größter Wert, niedriger ist besser) oder None"""
    ends = []
    for side in (1, 2):
        it = Item(); it.category = cat
        if not P._add(it, NUM.sub(lambda m: m[side], text).replace("+-", "-"), kind, None): return None
        ends.append(it.mods[0])
    a, b = ends
    tpl = lambda s: re.sub(r"(?<![\w.#])([+]?)\d+(?:\.\d+)?", r"\1#", s)
    fixed = a.value is not None and not NUM.search(text)
    trade = next(e["text"] for e in ENTRIES[a.ids[0]])
    trade = re.sub(r" \((Local|Global|Charm|Gold Piles|Jewel|Flask|Jewellery|Armour|Weapons|Tablets)\)$", "", trade)
    mine = german.get(norm(trade), {}); inv = norm(trade) != norm(text) and a.value is not None and a.value < 0
    de = mine.get((inv, False)) or mine.get((inv, True)) or (mine.get((False, False)) if not inv or text.startswith("-") else None) or ""
    v = (None, None) if a.value is None else tuple(sorted((a.value, b.value)))
    return tpl(NUM.sub("#", text)), de, a.ids, *v, a.lower_better
ENTRIES = collections.defaultdict(list)
for g in seed("stats")["result"]:
    for e in g["entries"]: ENTRIES[e["id"]].append(e)

def line(text, cat, kind):
    text = re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", text)
    if s := stat(text, cat, kind): return [s]
    parts = [stat(t, cat, kind) for t in text.split("\n")]
    if all(parts): return parts
    lost[text.replace("\n", " / ")] += 1
    return [p for p in parts if p]

def allowed(mod, tags):
    for w in mod["spawn_weights"]:
        if w["tag"] in tags: return w["weight"] > 0
    return False
DESECRATED = {k: v for k, v in MODS.items() if v["domain"] == "desecrated" and v["generation_type"] in ("prefix", "suffix")}
table, index = [], {}
def pool(tags, mods, cat):
    found = {}
    for affix, kind, k in sorted(mods, key=lambda x: (x[0], x[1], "#" not in NUM.sub("#", MODS[x[2]].get("text") or ""), x[2])):        # feste Reihenfolge, Texte mit Zahl zuerst
        m = MODS[k]; parts = line(m["text"], cat, kind) if m.get("text") else []
        if not parts: continue
        key = (affix, kind, tuple(tuple(p[2]) for p in parts), tuple(p[0] for p in parts) if parts[0][3] is None else None)
        e = found.setdefault(key, {"a": affix, "x": kind == "desecrated", "s": [[p[0], p[1], p[2], p[5]] for p in parts], "r": {}})
        e["r"][json.dumps([[p[3], p[4]] for p in parts])] = min(m["required_level"], e["r"].get(json.dumps([[p[3], p[4]] for p in parts]), 999))
    out = []
    for e in found.values():
        best = lambda r: abs(json.loads(r[0])[0][1] or 0)
        tiers = [[lvl, *json.loads(v)] for v, lvl in sorted(e["r"].items(), key=lambda r: (-r[1], -best(r)))]
        row = [e["a"], int(e["x"]), e["s"], tiers]; key = json.dumps(row)
        if key not in index: index[key] = len(table); table.append(row)
        out.append(index[key])
    return sorted(out, key=lambda i: (table[i][0], table[i][1], table[i][2][0][0].lstrip("+#% ").lower()))

CONQUERORS = {k: v for k, v in MODS.items() if v["domain"] == "conquerors" and v["generation_type"] in ("prefix", "suffix") and v.get("text") and "&lt;" not in v["text"]}
SPECIAL = {(int(v["generation_type"] == "suffix"), "explicit", k) for k, v in MODS.items() if k.startswith(("Essence", "Alloy")) and v.get("text") and v["generation_type"] in ("prefix", "suffix")}
def essence(t):
    """Modifier aus Essenzen, deren Itemart aus dem Namen hervorgeht. Für die übrigen nennen die Spieldaten keine, sie stehen nur in extra."""
    if "weapon" not in t and not {"wand", "staff", "sceptre"} & set(t): return set()
    hands = ("1H", "2H") if "bow" in t else ("2H",) if "two_hand_weapon" in t or "staff" in t else ("1H",)
    if {"wand", "staff"} & set(t): keys = [f"EssenceSpellSkillLevel{h}{p}1" for h in hands for p in ("", "Prefix")]
    elif "sceptre" in t: keys = []
    else: keys = [f"EssenceAttackSkillLevel{h}1" for h in hands] + [f"EssenceDamageasExtra{d}{'2H' if h == '2H' else '1'}" for h in hands for d in ("Physical", "Fire", "Cold", "Lightning")]
    return {(int(MODS[k]["generation_type"] == "suffix"), "explicit", k) for k in keys}

def together(mods, cat, limit):
    """Suchwert -> höchste Summe, wenn mehrere Modifier mit demselben Wert auf einem Item sind. Nur, wo das mehr ist als ein einzelner.
    Gleiche Gruppe schließt sich aus, je Seite höchstens limit, höchstens ein entweihter."""
    found = collections.defaultdict(dict)
    for side, kind, k in mods:
        if side > 1 or not MODS[k].get("text"): continue
        for p in line(MODS[k]["text"], cat, kind):
            if p[4] is not None and not p[5] and p[4] > 0:
                key = side, kind == "desecrated", frozenset(MODS[k].get("groups") or [k])
                found[p[2][0]][key] = max(p[4], found[p[2][0]].get(key, 0))
    out = {}
    for i, one in sorted(found.items()):
        rows = sorted(one.items(), key=lambda x: -x[1])
        def best(n, used, sides, des):
            if n == len(rows): return 0
            (side, d, g), v = rows[n]
            top = best(n + 1, used, sides, des)
            if not g & used and sides[side] < limit and not (d and des):
                top = max(top, v + best(n + 1, used | g, (sides[0] + (side == 0), sides[1] + (side == 1)), des or d))
            return top
        total = round(best(0, frozenset(), (0, 0), False), 2)
        if total > rows[0][1]: out[i] = total
    return out

classes, place = [], {}                                  # place: Basis -> (Itemart, Unterart)
for cls, name in CLASSES:
    groups = collections.defaultdict(lambda: [set(), set(), []])
    for tags, x in BY.get(cls, {}).items():
        names = [BASES[b]["name"] for b in x["bases"] if BASES[b]["release_state"] == "released" and "demigods" not in BASES[b]["tags"]]
        if not names or "not_for_sale" in tags and cls != "Jewels": continue
        t = tags.split(",")
        corrupt = {(2, "enchant", k) for f in x["mods"].get("corrupted", {}).values() for k in f if cls != "Relics"}      # durch Verderben
        attr = next((a[:-7] for a in t if a.endswith("_armour") and a[:-7] in ARMOUR), None)
        mods = {(int(g == "suffix"), "explicit", k) for g in ("prefix", "suffix") for f in x["mods"].get(g, {}).values() for k in f}
        mods |= {(int(v["generation_type"] == "suffix"), "desecrated", k) for k, v in DESECRATED.items() if allowed(v, t)}
        mods |= {(int(v["generation_type"] == "suffix"), "explicit", k) for k, v in CONQUERORS.items() if allowed(v, t)} | essence(t)
        mods |= corrupt
        if attr and cls in ("Gloves", "Boots", "Helmets", "Body Armours"): key = attr
        elif cls in ("Gloves", "Boots", "Helmets", "Body Armours"): continue
        else: key = frozenset(mods)
        g = groups[key]; g[0] |= set(t); g[1] |= mods; g[2] += names
    if not groups: continue
    cat = CATEGORY[cls]; variants, who = [], []
    limit = 2 if cls in ("Jewels", "Tablet") else 1 if "Flasks" in cls or cls == "Charms" else 3
    many = len(groups) > 1
    for key, (tags, mods, names) in groups.items():
        p = pool(tags, mods, cat); names = list(dict.fromkeys(names)); sums = together(mods, cat, limit)
        if key in ARMOUR: variants.append([*ARMOUR[key][:2], "", ARMOUR[key][2], p, sums]); who.append(names)
        elif many and cls != "Waystones":
            fine = [n for n in names if n in P.bases]
            variants += [[n, de_base.get(n, n), n, [], p, sums] for n in fine]; who += [[n] for n in fine]
        else: variants.append(["", "", "", [], p, sums]); who.append(names)
    most = {k: max(v[5].get(k, 0) for v in variants) for k in sorted({k for v in variants for k in v[5]})}
    if cls == "Waystones": variants = [["", "", "", [], sorted({i for v in variants for i in v[4]}, key=lambda i: (table[i][0], table[i][2][0][0].lstrip("+#% ").lower())), most]]
    if many and cls not in ("Waystones", "Jewels"):
        order = lambda i: (table[i][0], table[i][1], table[i][2][0][0].lstrip("+#% ").lower())
        full = {}
        for v in variants:                              # „egal“: alles, was auf irgendeiner Variante geht, je Modifier die längste Stufenliste
            for i in v[4]:
                k = json.dumps([table[i][0], table[i][1], [[s[0], s[2]] for s in table[i][2]]]); full[k] = max(full.get(k, i), i, key=lambda j: len(table[j][3]))
        variants.insert(0, ["", "", "", [], sorted(full.values(), key=order), most]); who.insert(0, [])
    if cls != "Waystones": place.update({n: (len(classes), i) for i, names in enumerate(who) for n in names})
    classes.append([cls, name, cat, limit, variants])
# Uniques: Modifier aus Path of Building, Sonderfälle mit wechselnden Modifiern aus den Spieldaten. Seite 3 = weder Präfix noch Suffix
def add(row):
    key = json.dumps(row)
    if key not in index: index[key] = len(table); table.append(row)
    return index[key]
def unique_mods(lines, cat, sure=()):
    """sure: Zeilen, die jedes Exemplar hat. Alle übrigen kommen in vary."""
    found, i, fixed = {}, 0, set()
    while i < len(lines):
        for n in (1, 2, 3, 4):
            s = stat("\n".join(lines[i:i + n]), cat, "explicit") if i + n <= len(lines) else None
            if s: break
        if not s: lost_unique[lines[i]] += 1; i += 1; continue
        fixed |= {tuple(s[2])} if lines[i] in sure else set()
        i += n; e = found.setdefault(tuple(s[2]), [s[0], s[1], s[2], s[5], []])
        if s[3] is not None: e[4] += s[3:5]
    for e in found.values():                          # von minus bis plus: das Vorzeichen sagt, was gemeint ist
        if e[4] and min(e[4]) < 0 < max(e[4]): e[0], e[3] = e[0].replace("% reduced ", "% increased "), False
    rows = {k: add([3, 0, [e[:4]], [[0, [min(e[4]), max(e[4])] if e[4] else [None, None]]]]) for k, e in found.items()}
    always.update(rows[k] for k in fixed)
    return list(rows.values())
HEAD = re.compile(r"(League|Requires|Version|Variant|Source|Limited to|Radius|LevelReq|Sockets|Selected [\w ]+|Has Alt [\w ]+|Base Type Id|Crafted|Allow [\w ]+|Grants Skill|Evasion|Armour|Energy Shield|Quality|Item Level)\b:?")
lost_unique, uniques, vary, always = collections.Counter(), {}, {}, set()       # vary: Modifier, die nicht jedes Exemplar hat
corrupt_of = {c[0]: sorted({i for v in c[4] for i in v[4] if table[i][0] == 2}) for c in classes}
base_of = collections.defaultdict(list)
for g in seed("items")["result"]:
    for e in g["entries"]:
        if e.get("name"): base_of[e["name"]].append(e["type"])
def put(name, rows):
    vary[name] = [i for i in dict.fromkeys(rows) if i not in always]; always.clear()
    if not vary[name]: del vary[name]
    cls = DE["classes"].get(base_of[name][0]); uniques[name] = list(dict.fromkeys(rows)) + corrupt_of.get(cls, [])
for f in sorted(Path(sys.argv[2]).glob("*.lua")):
    for block in re.findall(r"\[\[(.*?)\]\]", f.read_text("utf8"), re.S):
        L = [x.strip() for x in block.strip().splitlines() if x.strip()]; name = L[0]
        cls = name in base_of and DE["classes"].get(base_of[name][0])
        if not cls: continue
        versions = [x[9:] for x in L if x.startswith("Version: ")]; now = str(versions.index("Current") + 1) if "Current" in versions else None
        at = next((i for i, x in enumerate(L) if x.startswith("Implicits: ")), None)
        body = L[at + 1 + int(L[at].split()[1]):] if at is not None else [x for x in L[2:] if not HEAD.match(x)]; rest, sure = [], set()
        kinds = [x[9:] for x in L if x.startswith("Variant: ")]; current = str(kinds.index("Current") + 1) if "Current" in kinds else None
        for x in body:
            v = re.search(r"\{version:([\d,]+)\}", x)
            if v and now and now not in v[1].split(","): continue
            v = re.search(r"\{variant:([\d,]+)\}", x); own = not v or current in v[1].split(",")       # alte Fassung oder wechselnder Modifier
            x = re.sub(r"\{[^}]*\}", "", x)
            if own: sure.add(x)
            if x not in rest: rest.append(x)
        put(name, unique_mods(rest, CATEGORY[cls], sure))
random = lambda test: [v["text"] for k, v in MODS.items() if v.get("text") and test(k, v)]
clean = lambda ts: [x for t in ts for x in [re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", t)]]
def loose(texts, cat):                                # jeder Text für sich, sonst Zeile für Zeile
    return list(dict.fromkeys(i for t in clean(texts) for i in (unique_mods([t], cat) if stat(t, cat, "explicit") else unique_mods(t.split("\n"), cat))))
for name, start in (("Grip of Kulemak", ("PassageUnique", "TokenOfPassage")), ("Loreweave", ("UniqueLoreweave",)), ("Against the Darkness", ("UniqueJewelRadius",))):
    if name in base_of and name not in uniques: put(name, loose(random(lambda k, v: k.startswith(start)), CATEGORY[DE["classes"][base_of[name][0]]]))
heart = {(s, "explicit", k) for k, v in MODS.items() for s, tag in enumerate(("heart_unique_jewel_prefix", "heart_unique_jewel_suffix")) if any(w["tag"] == tag and w["weight"] for w in v["spawn_weights"])}
put("Heart of the Well", pool(set(), heart, "jewel"))
print(len(uniques), "Uniques, ohne Liste:", sorted(set(base_of) - set(uniques)), "| Zeilen ohne Suchwert:", len(lost_unique), list(lost_unique)[:40])
german = {}                                         # fehlender deutscher Text: derselbe Suchwert steht meist bei einer anderen Itemart
bare = lambda s: s.lstrip("+").lower()
for row in table:
    for s in row[2]:
        if s[1]: german.setdefault((s[2][0].split(".", 1)[1], bare(s[0])), s[1])
for row in table:
    for s in row[2]: s[1] = s[1] or german.get((s[2][0].split(".", 1)[1], bare(s[0])), "")
other = {e["id"].split(".", 1)[1] for es in ENTRIES.values() for e in es if e["id"].split(".")[0] in ("implicit", "rune", "enchant")}
extra = []                                           # je Itemart [Nummer, eindeutig]: Essenz- und Legierungs-Modifier ohne bekannte Itemart. Nicht eindeutig: kann im Guide auch eine Rune oder feste Eigenschaft sein
for cls, _, cat, _, variants in classes:
    mine = {json.dumps([s[2] for s in table[i][2]]) for v in variants for i in v[4] if table[i][0] < 2}
    rows = pool(set(), SPECIAL, cat) if cat.startswith(("weapon", "armour", "accessory")) else []
    extra.append([[i, int(not any(s[2][0].split(".", 1)[1] in other for s in table[i][2]))] for i in rows if json.dumps([s[2] for s in table[i][2]]) not in mine])
out = {"classes": classes, "mods": table, "uniques": uniques, "vary": vary, "extra": extra}
(R / "tools/mods.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), "utf8")
print(len(classes), "Itemarten,", len(table), "Modifier,", (R / "tools/mods.json").stat().st_size // 1024, "KB; ohne Suchwert:", len(lost))
[print("  ", n, t[:150]) for t, n in lost.most_common(40)]
no = {s[1] == "" and s[0] for m in table for s in m[2]} - {False}; print("ohne deutschen Text:", len(no), list(no)[:25])

# Namen für die Namenssuche: [englisch, deutsch, Art, Basis (nur Uniques), Basis deutsch, Itemart, Unterart]
ONE = dict(zip([c for c, _ in CLASSES], [("Ring", "Ring"), ("Amulet", "Amulett"), ("Belt", "Gürtel"), ("Gloves", "Handschuhe"), ("Boots", "Stiefel"), ("Helmet", "Helm"),
    ("Body Armour", "Körperrüstung"), ("Tower Shield", "Turmschild"), ("Crest Shield", "Wappenschild"), ("Targe", "Tartsche"), ("Buckler", "Faustschild"), ("Focus", "Fokus"),
    ("Quiver", "Köcher"), ("Bow", "Bogen"), ("Crossbow", "Armbrust"), ("Quarterstaff", "Kampfstab"), ("Spear", "Speer"), ("One Hand Mace", "Einhandstreitkolben"),
    ("Two Hand Mace", "Zweihandstreitkolben"), ("One Hand Sword", "Einhandschwert"), ("Two Hand Sword", "Zweihandschwert"), ("One Hand Axe", "Einhandaxt"), ("Two Hand Axe", "Zweihandaxt"),
    ("Claw", "Klaue"), ("Dagger", "Dolch"), ("Flail", "Flegel"), ("Talisman", "Talisman"), ("Wand", "Zauberstab"), ("Staff", "Stab"), ("Sceptre", "Zepter"), ("Trap", "Falle"),
    ("Jewel", "Juwel"), ("Tablet", "Tafel"), ("Waystone", "Wegstein"), ("Charm", "Phiole"), ("Life Flask", "Lebensfläschchen"), ("Mana Flask", "Manafläschchen"), ("Relic", "Relikt")]))
item_class = collections.defaultdict(set)
for b in BASES.values(): item_class[b["name"]].add(b["item_class"])
def sort_of(group, name):
    c = " ".join(item_class[name])
    if group == "gem":
        if name.startswith("Uncut "): return "gem", "Uncut Gem", "Ungeschliffene Gemme"
        return ("gem", "Support Gem", "Unterstützungsgemme") if "Support" in c and "Active" not in c else ("gem", "Skill Gem", "Fertigkeitengemme")
    if group == "currency":
        if "Omen" in c: return "currency", "Omen", "Omen"
        if "VaultKey" in c: return "currency", "Key", "Schlüssel"
        if "SoulCore" in c: return ("currency", "Rune", "Rune") if re.search(r"\bRune\b", name) else ("currency", "Augment", "Verstärkung")
        return ("currency", "Essence", "Essenz") if "Essence" in name else ("currency", "Currency", "Währung")
    return ("currency", "Wombgift", "Wombgift") if group == "wombgift" else ("normal", "Map Item", "Kartengegenstand")
de_unique = {en: de for de, hits in DE["uniques"].items() for en, _ in hits}
for en, de in DE.get("also", {}).items(): de_base.setdefault(en, de)
sorts, names, seen = [], [], set()
number = {c[0]: i for i, c in enumerate(classes)}
for g in seed("items")["result"]:
    current = {e["name"] for e in g["entries"] if e.get("name") and not e.get("disc")}
    for e in g["entries"]:
        n, t = e.get("name"), e["type"]
        if (n, t) in seen or e.get("disc") and n in current: continue
        seen.add((n, t)); cls = DE["classes"].get(t)
        if cls in ONE: s = ("unique" if n else "normal", *ONE[cls])
        else: s = ("unique", "", "") if n else sort_of(g["id"], t)
        if s not in sorts: sorts.append(s)
        if n: names.append([n, de_unique.get(n, n), sorts.index(s), t, de_base.get(t, t)])
        else: names.append([t, de_base.get(t, t), sorts.index(s), "", "", *(place.get(t) or ((number[cls], 0) if cls in number else ()))])
(R / "tools/names.json").write_text(json.dumps({"sorts": sorts, "names": names}, ensure_ascii=False, separators=(",", ":")), "utf8")
print(len(names), "Namen,", len(sorts), "Arten,", (R / "tools/names.json").stat().st_size // 1024, "KB;", "Basen ohne Unterart:", len([1 for x in names if len(x) == 7 and x[0] not in place]))
