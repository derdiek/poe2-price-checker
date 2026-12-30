"""Welche DPS-Zeilen eine Waffe zeigt und mit welcher gesucht wird, dazu der Abgleich mit den Werten der Trade-Seite."""
import json
from corpus_check import P, R, text, trade
def weapon(*dmg):
    return P.parse("\n".join(["Item Class: Two Hand Swords", "Rarity: Rare", "Test Edge", "Ancestral Sword", "--------", "Quality: +20% (augmented)", *dmg,
                              "Attacks per Second: 2.00", "--------", "Item Level: 80", "--------", "Gain 63 Life per enemy killed"]))
rows = lambda it: [(m.prop, m.value, m.enabled) for m in it.mods if m.kind == "prop"]
phys, fire, cold, chaos = "Physical Damage: 90-110 (augmented)", "Fire Damage: 80-120 (augmented)", "Cold Damage: 5-15 (augmented)", "Chaos Damage: 90-110 (augmented)"
assert rows(weapon(phys)) == [("pdps", 200, True)]
assert rows(weapon(fire, cold)) == [("edps", 220, True)]
assert rows(weapon(phys, fire)) == [("dps", 400, True), ("pdps", 200, False), ("edps", 200, False)]
assert rows(weapon(phys, cold)) == [("dps", 220, False), ("pdps", 200, True), ("edps", 20, False)]
assert rows(weapon(phys, chaos)) == [("dps", 400, True), ("pdps", 200, False)], rows(weapon(phys, chaos))
q = trade.Client.build_query(None, (i := weapon(phys, fire)), [m for m in i.mods if m.enabled], 1, .1, {})
assert list(q["filters"]["equipment_filters"]["filters"]) == ["dps"], q
n = mixed = 0
for x in json.loads((R / "tests/corpus.json").read_text("utf8")):
    raw = x["item"]; ext = raw.get("extended") or {}
    if not ext.get("dps") or raw.get("rarity") == "Unique": continue
    got = {m.prop: m.value for m in P.parse(text(raw)).mods if m.kind == "prop" and "dps" in m.prop}
    mixed += len(got) > 1
    for k, v in got.items():
        n += 1; assert abs(v - ext[k]) <= max(1.5, ext[k] * .01), (raw.get("name"), k, v, ext[k])
print("DPS-Prüfung bestanden:", n, "Werte mit der Trade-Seite verglichen,", mixed, "gemischte Waffen")
