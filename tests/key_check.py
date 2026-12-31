"""Pflichtwerte (Skill-Level, Lauftempo, Spirit) dürfen in keiner Suchstufe fehlen. Keine echten Anfragen."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R), str(R / "tests")]; sys.stdout.reconfigure(encoding="utf8")
from corpus_check import P, text, trade
C = trade.Client
def queries(i, d=.1):
    s, k = C.plan(C, i); return [(C.build_query(None, i, a, n, d, {}), t) for a, n, t in s], k
A = """Item Class: Amulets
Rarity: Rare
Hypnotic Rosary
Pearlescent Amulet
--------
Item Level: 46
--------
{ Implicit Modifier }
+7(7-10)% to all Elemental Resistances
--------
{ Prefix Modifier "a" (Tier: 6) }
20(20-26)% increased maximum Energy Shield
{ Suffix Modifier "b" (Tier: 6) }
+14(13-16) to Intelligence
{ Suffix Modifier "c" (Tier: 2) }
+2 to Level of all Melee Skills
{ Desecrated Suffix Modifier "d" (Tier: 4) }
+22(21-24) to Dexterity"""
i = P.parse(A); assert not i.unknown, i.unknown
qs, k = queries(i); key = next(m for m in i.mods if m.key); assert "Melee" in key.text and key.bound(.5) == 2
for q, t in qs: print("*" if t == qs[k][1] else " ", t, "|", [(g["value"]["min"], len(g["filters"])) for g in q["stats"]], "Umfang", C._cost(q))
def always(i, qs):
    for m in (m for m in i.mods if m.key and m.enabled):
        for q, t in qs: assert any(g["value"]["min"] == 1 and {f["id"] for f in g["filters"]} == set(m.ids) for g in q["stats"] if g["type"] == "count"), (i.title, m.text, t)
always(i, qs); assert qs[-1][0]["stats"] == [{"type": "count", "value": {"min": 1}, "filters": [{"id": x, "value": {"min": 2}} for x in key.ids]}]
key.enabled = False; assert all("Pflicht" not in t for _, t in queries(i)[0])           # abgewählt: keine Pflicht mehr
from pricecheck.item import KEY
for s, want in (("Bow Attacks fire 2 additional Arrows", 1), ("Bow Attacks fire an additional Arrow", 1), ("12% Surpassing chance to fire an additional Projectile", 1), ("35% increased Movement Speed", 1), ("+3 to Level of all Minion Skills", 1),
                ("Projectiles have 20% chance for an additional Projectile when Forking", 0), ("10% increased Movement Speed while Sprinting", 0), ("+20 to maximum Life", 0), ("30% increased Fire Damage", 0)):
    assert bool(KEY.match(s)) == bool(want), s
n, big = 0, 0
for r in json.loads((R / "tests/corpus.json").read_text("utf8")):
    i = P.parse(text(r["item"])); ks = [m.text for m in i.mods if m.key]
    if ks:
        n += 1; qs, _ = queries(i); always(i, qs); big = max(big, max(C._cost(q) for q, _ in qs)); n <= 8 and print("  ", i.base, ks)
        few = C._slim(i, [m for m in i.mods if m.enabled]); assert all(m in few for m in i.mods if m.key and m.enabled)
print("Pflichtwert-Prüfung bestanden,", n, "Items aus dem Markt, größter Umfang", big)
