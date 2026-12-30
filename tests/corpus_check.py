"""Vergleicht den Parser mit echten Angeboten: die API nennt zu jedem Modifier die richtige Stat-ID."""
import json, re, sys
from collections import Counter
from pathlib import Path
R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R))
from pricecheck import trade
from pricecheck.item import Parser, CATEGORY
strip = lambda s: re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", s)
P = Parser(trade.reference("stats"), trade.reference("items"))
CLS = {"Bow":"Bows","Quarterstaff":"Quarterstaves","Body Armour":"Body Armours","Shield":"Shields","Ring":"Rings","Amulet":"Amulets",
 "Belt":"Belts","Jewel":"Jewels","Waystone":"Waystones","Sceptre":"Sceptres","Helmet":"Helmets","Gloves":"Gloves","Boots":"Boots",
 "Charm":"Charms","Focus":"Foci","Buckler":"Bucklers","Targe":"Targes","Crest Shield":"Crest Shields","Tower Shield":"Tower Shields","Quiver":"Quivers"}
def text(i):
    pr = [(strip(p["name"]), [v[0] for v in p["values"]]) for p in i.get("properties", [])]
    first = pr[0][0] if pr else ""
    cls = CLS.get(first.replace("Vaal ","").replace("Ezomyte ","")) or ("Tablet" if "Tablet" in i["baseType"] else "Waystones" if "Waystone" in i["baseType"] else "Jewels" if not pr else first)
    L = ["Item Class: " + cls, "Rarity: " + i["rarity"]] + [x for x in (i.get("name"), i["typeLine"]) if x] + ["--------"]
    for n, v in pr:
        if v: L.append(f"{n}: {', '.join(v)}")
    L += ["--------", f"Item Level: {i['ilvl']}"]
    for k, tag in (("enchantMods","enchant"),("runeMods","rune")):
        if i.get(k): L.append("--------"); L += [f"{l} ({tag})" for m in i[k] for l in strip(m["description"]).split("\n")]
    if i.get("implicitMods"):
        L.append("--------")
        for m in i["implicitMods"]: L += ["{ Implicit Modifier }", strip(m["description"])]
    if i.get("explicitMods"):
        L.append("--------")
        for m in i["explicitMods"]:
            d = {"fractured":"Fractured ","desecrated":"Desecrated ","crafted":"Crafted "}.get(m.get("domain"), "")
            L += ["{ %sPrefix Modifier \"X\" (Tier: 1) }" % d, strip(m["description"])]
    if i.get("corrupted"): L += ["--------", "Corrupted"]
    return "\n".join(L)
if __name__ == "__main__":
    ok = 0; bad = Counter(); props = []
    for r in json.loads((R/"tests/corpus.json").read_text("utf8")):
        i = r["item"]; it = P.parse(text(i))
        if not it.category: bad["Klasse? " + it.cls] += 1
        got = {x for m in it.mods for x in m.ids}
        for k in ("implicitMods","explicitMods","runeMods","enchantMods"):
            for m in i.get(k, []):
                h = m["hash"].replace("stat.", "", 1)
                if h in got or "explicit." + h.split(".", 1)[1] in got: ok += 1
                else: bad[(it.cls, h, strip(m["description"]), str([x.ids for x in it.mods if x.text.split()[-1:] == strip(m["description"]).split()[-1:]][:1]))] += 1
        for u in it.unknown: bad["unbekannt: " + u] += 1
        ex = i.get("extended", {})
        for m in it.mods:
            if m.kind == "prop" and ex.get(m.prop) and abs(ex[m.prop] / m.value - 1) > .02: props.append((it.cls, m.prop, m.value, ex[m.prop], it.quality))
        if any(m.kind=="prop" for m in it.mods): ok += 0
    print("richtig:", ok, "falsch:", sum(bad.values()))
    for b, n in bad.most_common(60): print(n, b)
    print("Werte abweichend:", props)
