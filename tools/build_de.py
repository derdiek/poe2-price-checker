"""Baut pricecheck/seed/de.json: Zuordnung deutscher Spieltexte zu den englischen der Trade-API.

Aufruf: python tools/build_de.py <Ordner mit de/{stats,items,static}.json der Trade-API und ee2/de_{stats,items}.ndjson>
Quellen: de.pathofexile.com/api/trade2/data/... sowie die Sprachdaten von Exiled Exchange 2
(https://github.com/Kvan7/Exiled-Exchange-2, MIT License, Copyright (c) 2020 Alexander Drozdov).
"""
import json, re, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent; SEED = R / "pricecheck/seed"; D = Path(sys.argv[1])
sys.path.insert(0, str(R)); sys.stdout.reconfigure(encoding="utf8")
load = lambda p: json.loads(p.read_text("utf8"))
lines = lambda p: [json.loads(l) for l in p.read_text("utf8").splitlines() if l.strip()]
SUFFIX = re.compile(r" \((Local|Global|Charm|Gold Piles|Jewel|Flask|Jewellery|Armour|Weapons|Tablets)\)$")
SUFFIX_DE = re.compile(r" \((Lokal|Global|Phiole|Goldhaufen|Juwel|Fläschchen|Schmuck|Rüstung|Waffen|Tafeln)\)$")
CLS = {"Body Armour": "Body Armours", "Helmet": "Helmets", "Gloves": "Gloves", "Boots": "Boots", "Shield": "Tower Shields", "Buckler": "Bucklers",
       "Focus": "Foci", "Targe": "Targes", "CrestShield": "Crest Shields", "One Hand Mace": "One Hand Maces", "Two Hand Mace": "Two Hand Maces",
       "Warstaff": "Quarterstaves", "Crossbow": "Crossbows", "Bow": "Bows", "Spear": "Spears", "Two Hand Sword": "Two Hand Swords",
       "Talisman": "Talismans", "Amulet": "Amulets", "Ring": "Rings", "Dagger": "Daggers", "One Hand Sword": "One Hand Swords", "TrapTool": "Traps",
       "Belt": "Belts", "Staff": "Staves", "Map": "Waystones", "Wand": "Wands", "Flail": "Flails", "Two Hand Axe": "Two Hand Axes",
       "One Hand Axe": "One Hand Axes", "Charm": "Charms", "Quiver": "Quivers", "Sceptre": "Sceptres", "Jewel": "Jewels", "TowerAugment": "Tablet",
       "Relic": "Relics", "Claw": "Claws"}

en = {e["id"]: e for g in load(SEED / "stats.json")["result"] if g["id"] != "pseudo" for e in g["entries"]}
api = {e["id"]: e for g in load(D / "de/stats.json")["result"] if g["id"] != "pseudo" for e in g["entries"]}
stats, skipped = {}, 0
def add(de, eng, neg, value):
    global skipped
    de = re.sub(r"[ \t]*\n[ \t]*", "\n", de.strip()); eng = re.sub(r"[ \t]*\n[ \t]*", "\n", eng)
    if de.count("#") + (value is not None) < eng.count("#"):
        skipped += 1
        return
    row = [de, eng, int(neg), value if de.count("#") < eng.count("#") else None]
    if row not in stats.setdefault(de, []):
        stats[de].append(row)
for i, e in api.items():
    if i in en and "option" not in en[i]:
        add(SUFFIX_DE.sub("", e["text"]), SUFFIX.sub("", en[i]["text"]), 0, None)
for x in lines(D / "ee2/de_stats.ndjson"):
    for s in x.get("stats", [x]):
        texts = {SUFFIX.sub("", en[i]["text"]) for v in ((s.get("trade") or {}).get("ids") or {}).values() for i in v if i in en and "option" not in en[i]}
        for m in s.get("matchers", []):
            for eng in sorted(texts):
                add(m["string"], eng, m.get("negate", False), m.get("value"))

items, cats, double, also = {}, {}, set(), {}
def name(de, eng, strong=False):
    if de and eng:
        if items.get(de, eng) != eng:
            double.add(de)
            also[items[de] if strong else eng] = de        # zwei englische Namen, ein deutscher
            if not strong:
                return
        items[de] = eng
known = {e["type"] for g in load(SEED / "items.json")["result"] for e in g["entries"]}
rows = lines(D / "ee2/de_items.ndjson")
for x in rows:
    if x["namespace"] != "UNIQUE" and x["refName"] in known: name(x.get("name"), x["refName"])
for x in rows:
    c = (x.get("craftable") or {}).get("category")
    if c in CLS: cats[x["refName"]] = CLS[c]
    elif c == "Flask": cats[x["refName"]] = "Mana Flasks" if "Mana" in x["refName"] else "Life Flasks"
    if x["namespace"] != "UNIQUE": name(x.get("name"), x["refName"])
st = {e["id"]: e["text"] for g in load(SEED / "static.json")["result"] for e in g["entries"] if e["id"] != "sep"}
for g in load(D / "de/static.json")["result"]:
    for e in g["entries"]:
        if e["id"] in st: name(e["text"], st[e["id"]], True)
uniques = {}                                                 # deutscher Name -> [[englischer Name, [Basen]], ...], denn manche teilen sich einen
RENAMED = {"Brynabas": "Byrnabas", "The Immortan": "The Road Warrior", "Splinter of Loratta": "Splinter of Lorrata"}      # heißen auf der Trade-Seite anders
for x in rows:
    if x["namespace"] == "UNIQUE" and x.get("name"):
        x["refName"] = RENAMED.get(x["refName"], x["refName"])
        same = uniques.setdefault(x["name"], [])
        u = next((u for u in same if u[0] == x["refName"]), None)
        if not u: same.append(u := [x["refName"], []])
        if (b := x["unique"].get("base")) and b not in u[1]: u[1].append(b)
# Fehlen in den Sprachdaten, von Hand aus der deutschen und englischen Item-Liste der Trade-Seite zugeordnet.
for de, eng in {"Der beißende Sturm": "The Biting Gale", "Eshteras Weg": "Eshtera's Path", "Gelübde der Absolution": "Pledge of Absolution",
                "Geschmolzene Lehre": "Molten Tenet", "Hörner von Brynden": "Horns of Brynden", "Naomas Gelübde": "Vow of Naoma",
                "Safrins Entschlossenheit": "Safrin's Resolve", "Träumerei": "Reverie", "Zaidas Langlebigkeit": "Zaida's Longevity"}.items():
    bases = [e["type"] for g in load(SEED / "items.json")["result"] for e in g["entries"] if e.get("name") == eng]
    if bases and not any(u[0] == eng for u in uniques.get(de, [])):
        uniques.setdefault(de, []).append([eng, bases])
out = {"stats": [r for v in stats.values() for r in v], "items": items, "uniques": uniques, "classes": cats, "also": also}
(SEED / "de.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), "utf8")
print("Vorlagen", len(out["stats"]), "übersprungen", skipped, "mehrdeutig", sum(len({r[1] for r in v}) > 1 for v in stats.values()),
      "| Namen", len(items), "mehrdeutig", len(double), sorted(double)[:12], "| Uniques", len(uniques), "| Klassen", len(cats))
print("gleicher deutscher Name:", {de: u for de, u in uniques.items() if len(u) > 1})
missing = [i for i, e in en.items() if "option" not in e and SUFFIX.sub("", e["text"]) not in {r[1] for r in out["stats"]}]
print("ohne deutsche Vorlage", len(missing), [en[i]["text"] for i in missing[:5]])
