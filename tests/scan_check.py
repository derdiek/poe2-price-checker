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
raw = json.loads((R / "tests/remnant_hover.json").read_text("utf8"))
def hover(y, x=300, raw=raw["lines"], scale=1.6):
    L = scan.Lines(); L.raw, L.scale = raw, scale
    return scan.hovered_gem(L, (x, y), P.gems, G)
rows = {112: "Rain of Blades", 175: "Runic Infusion", 301: "Fist Of Kalguur", 490: "Hollow Shell", 553: "Explosive Transmutation", 616: "Animus Splinters"}
for y, n in rows.items():
    for d in (-24, 0, 24): assert hover(y + d) == (n, 17), (y + d, hover(y + d))
assert hover(49) is None and hover(720) is None, "Verisium und leere Fläche sind keine Gemme"
no = [l for l in raw["lines"] if not l["t"].startswith("LEVEL")]
assert hover(553, raw=no) == ("Explosive Transmutation", 0), "Requires: Level 72 ist nicht das Level der Gemme"
at = lambda *t: hover(553, raw=no + [{"t": s, "x": 1187, "y": 737 + 200 * i, "h": 25} for i, s in enumerate(t)])[1]
assert (at("LEVEL: I7"), at("Stufe: 9"), at("LEVEL 72"), at("LEVEL: 17", "LEVEL: 3"), at("LEVEL: 72")) == (17, 9, 0, 0, 0)
half = [{**l, **{k: l[k] / 1.6 for k in "xyh"}} for l in raw["lines"]]
assert hover(553, raw=half, scale=1) == ("Explosive Transmutation", 17)
assert [n for n, _ in scan.find_items(scan.in_order(raw["lines"]), ids, G, P.gems)] == [n for n, _ in want], "Liste neben offenem Fenster"
print("Scan-Prüfung bestanden:", len(want), "Belohnungen")
