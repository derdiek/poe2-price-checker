"""Wertebereiche von Minus bis Plus: +38(-40-+40)% muss als 38 gelesen werden, englisch und deutsch."""
from corpus_check import P
EN = """Item Class: Rings
Rarity: Unique
Ventor's Gamble
Gold Ring
--------
Item Level: 81
--------
{ Implicit Modifier }
12(6-15)% increased Rarity of Items found
--------
{ Unique Modifier — Life }
+66(0-80) to maximum Life
{ Unique Modifier }
+8(-10-+10) to Spirit
{ Unique Modifier }
16(-40-40)% increased Rarity of Items found
{ Unique Modifier — Elemental, Fire, Resistance }
+38(-40-+40)% to Fire Resistance
{ Unique Modifier — Elemental, Cold, Resistance }
-13(-40-+40)% to Cold Resistance
{ Unique Modifier — Elemental, Lightning, Resistance }
+33(-40–+40)% to Lightning Resistance
{ Unique Modifier }
-1.5 seconds to Minion Revival timer when you cast Bunkerbuster
{ Unique Modifier }
Minions Revive 40(50-30)% slower
"""
DE = """Gegenstandsklasse: Ringe
Seltenheit: Einzigartig
Ventors Glücksspiel
Goldring
--------
Gegenstandsstufe: 81
--------
{ Einzigartiger Modifikator }
+38(-40-+40)% zu Feuerwiderstand
{ Einzigartiger Modifikator }
-13(-40-+40)% zu Kältewiderstand
"""
ITEMS = [EN]
if __name__ == "__main__":
    i = P.parse(EN); v = {m.ids[0]: (m.value, m.roll) for m in i.mods if m.kind == "explicit"}
    assert not i.unknown, i.unknown
    assert [round(x[0]) for x in v.values()] == [66, 8, 16, 38, -13, 33, 2, -40], v
    assert abs(v["explicit.stat_3372524247"][1] - 78 / 80) < .001
    name = next(d for d, h in P.german.uniques.items() if any(x[0] == "Ventor's Gamble" for x in h)) if hasattr(P.german, "uniques") else None
    if name: DE = DE.replace("Ventors Glücksspiel", name)
    g = P.parse(DE); assert not g.unknown, g.unknown
    assert [m.value for m in g.mods if "Resistance" in m.text] == [38, -13], [(m.text, m.value) for m in g.mods]
    print("Bereichs-Prüfung bestanden, deutsch als", g.name or g.base)
