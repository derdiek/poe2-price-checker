"""Ergebnisliste: wie viele der gesuchten Werte passen, an echten Angeboten."""
import json
from corpus_check import P, R, text
from pricecheck import app, compare as c
n = 0
for x in json.loads((R / "tests/corpus.json").read_text("utf8")):
    raw = x["item"]; w = c.snapshot([m for m in P.parse(text(raw)).mods if m.value and m.ids and not m.lower_better], 0)
    if not w: continue
    assert c.matches(w, raw, P.stats) == (len(w), len(w)); n += 1
    w[0]["bound"] = w[0]["own"] + abs(w[0]["own"]) + 1; assert c.matches(w, raw, P.stats) == (len(w) - 1, len(w))
    for s in w: s.update(ids=["explicit.stat_0"], kind="explicit")
    assert c.matches(w, raw, P.stats) == (0, len(w))
assert n > 80, n
assert [app.match_color(*v) for v in ((5, 5), (4, 5), (3, 5), (2, 5), (0, 1))] == [app.GREEN, app.SURE[2][1], app.SURE[2][1], app.SCRAP, app.SCRAP]
print("Treffer je Angebot geprüft:", n, "Items")

# Gleicher Modifier aus zwei Quellen (fixiert und normal) steht getrennt im Angebot, zählt aber zusammen
def two(*mods): return {"explicitMods": [{"description": d, "hash": f"stat.{g}.{h}"} for g, h, d in mods]}
def want(h, bound, lower=False): return [{"text": "x", "kind": "explicit", "prop": "", "ids": [f"explicit.{h}"], "own": None, "lower": lower, "bound": bound}]
PH, AD = "stat_1509134228", "stat_1940865751"
raw = two(("fractured", PH, "170% increased [Physical|Physical] Damage"), ("explicit", PH, "64% increased [Physical|Physical] Damage"))
rows, other = c.compare(want(PH, 210), raw, P.stats); assert rows[0]["state"] == "ok" and rows[0]["value"] == 234 and rows[0]["parts"] == ["170% increased Physical Damage", "64% increased Physical Damage"] and not other, (rows, other)
assert c.matches(want(PH, 240), raw, P.stats) == (0, 1)
raw = two(("crafted", AD, "Adds 20 to 30 Physical Damage"), ("explicit", AD, "Adds 30 to 50 Physical Damage")); rows = c.compare(want(AD, 61.65), raw, P.stats)[0]; assert rows[0]["value"] == 65 and rows[0]["state"] == "ok", rows
