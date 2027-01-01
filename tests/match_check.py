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
