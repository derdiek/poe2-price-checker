"""Jedes Unique der englischen Item-Liste muss mit seinem deutschen Namen und jeder seiner Basen wiedergefunden werden."""
import json
from corpus_check import P, R
G = P.german; names = {}
for de, same in G.uniques.items():
    for en, _ in same: names.setdefault(en, []).append(de)
good, bad, none = 0, [], []
for g in json.loads((R / "pricecheck/seed/items.json").read_text("utf8"))["result"]:
    for e in g["entries"]:
        if not e.get("name"): continue
        if e["name"] not in names: none.append(e["name"]); continue
        for de in names[e["name"]]:
            i = P.parse(f"Gegenstandsklasse: Egal\nSeltenheit: Einzigartig\n{de}\n{G.name(e['type'])}\n--------\nGegenstandsstufe: 80")
            if (i.name, i.base) == (e["name"], e["type"]): good += 1
            else: bad.append((de, G.name(e["type"]), "soll", e["name"], e["type"], "ist", i.name, i.base))
for b in bad: print(b)
i = P.parse("Gegenstandsklasse: Helme\nSeltenheit: Einzigartig\nAtziris Verachtung\nGolddiadem\n--------\nGegenstandsstufe: 81")
assert (i.name, i.base, i.title) == ("Atziri's Disdain", "Gold Circlet", "Atziris Verachtung"), i
assert not bad and not none, (bad, none)
print("Uniques auf Deutsch: richtig", good, "falsch 0")
