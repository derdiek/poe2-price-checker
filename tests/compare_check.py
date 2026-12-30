"""Jedes echte Angebot gegen sich selbst verglichen muss vollständig passen; veränderte Werte müssen auffallen."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R), str(R/"tests")]; sys.stdout.reconfigure(encoding="utf8")
from corpus_check import P, text
from pricecheck import compare as c
n = 0; bad = []; miss = low = 0
for r in json.loads((R/"tests/corpus.json").read_text("utf8")):
    raw = r["item"]; it = P.parse(text(raw))
    rows, other = c.compare(c.snapshot(it.mods, .1), raw, P.stats)
    n += len(rows)
    for x, m in zip(rows, it.mods):
        if x["state"] != "ok" or (x["value"] is None) != (m.value is None) or (m.value is not None and abs(x["value"] - m.value) > abs(m.value) * .02 + .06):
            bad.append((it.title, m.text, m.value, x["value"], x["state"]))
    other = [o for o in other if o not in {c.plain(u) for u in raw.get("utilityMods", [])}]      # feste Charm-Effekte
    if other: bad.append((it.title, "übrig", other))
    w = c.snapshot([m for m in it.mods if m.value and m.ids], 0)
    for s in w: s["bound"] = s["own"] - abs(s["own"]) if s["lower"] else s["own"] + abs(s["own"])
    low += sum(x["state"] != "low" for x in c.compare(w, raw, P.stats)[0])
    for s in w: s["ids"] = ["explicit.stat_0"]; s["kind"] = "explicit"
    miss += sum(x["state"] != "missing" for x in c.compare(w, raw, P.stats)[0])
print(n, "Werte verglichen, Abweichungen:", len(bad), "| nicht als zu niedrig erkannt:", low, "| nicht als fehlend erkannt:", miss)
for b in bad[:25]: print(b)
