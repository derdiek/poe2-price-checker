"""Belohnungsliste aus einem echten Bildschirmfoto (erkannte Zeilen in remnant_gems.json) und kritische Schreibweisen."""
import json, sys
from corpus_check import P, R, trade
from pricecheck import scan
ids = trade.Prices("X", trade.reference("static")).ids; G = P.german.items
want = [("Verisium", 0)] + [(n, 1) for n in ("Rain of Blades", "Runic Infusion", "Runic Extraction", "Fist Of Kalguur", "Wardbound Minions",
        "Voltaic Barrier", "Hollow Shell", "Explosive Transmutation", "Animus Splinters")]
lines = scan.in_order(json.loads((R / "tests/remnant_gems.json").read_text("utf8"))["lines"])
for g in (None, G): assert scan.find_items(lines, ids, g, P.gems) == want, scan.find_items(lines, ids, g, P.gems)
f = lambda *l: scan.find_items(l, ids, G, P.gems)
assert f("Fertigkeit: Klingenregen") == [("Rain of Blades", 1)] and f("Skill; Hollow Shel1") in ([], [("Hollow Shell", 1)])
assert f("Hollow Shell", "Archmage") == [], "Gemmen ohne Skill: davor sind Spieltext"
assert f("3x Exalted Orb", "Chaos Orb x5") == [("Exalted Orb", 3), ("Chaos Orb", 5)]
print("Scan-Prüfung bestanden:", len(want), "Belohnungen")
