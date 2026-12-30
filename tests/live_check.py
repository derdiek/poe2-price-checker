"""Ein paar echte Suchen von Anfang bis Ende (verbraucht Anfragen am Limit der Trade-Seite)."""
import json, sys, time
sys.path.insert(0, "tests")
from corpus_check import P, R, text, trade
sys.stdout.reconfigure(encoding="utf8")
L = trade.leagues()[0]
c = trade.Client(L); p = trade.Prices(L, trade.reference("static"))
t = time.time(); p.refresh(); print("Kurse", len(p.data), round(time.time() - t, 1), "s", p.lookup("Divine Orb"), p.lookup("Ahn's Citadel"))
C = json.loads((R/"tests/corpus.json").read_text("utf8"))
_s = c._search
def logged(q):
    r = _s(q); print("      komplex", r.get("complexity"), "Treffer", r["total"], flush=True); return r
c._search = logged
for n in map(int, sys.argv[1:]):
    it = P.parse(text(C[n]["item"])); print("\n#", n, it.title, it.base, it.cls)
    for m in it.mods: print("   ", "x" if m.enabled else "-", m.text.replace("\n", " / "), m.value, ">=" , m.bound(.1), m.note)
    t = time.time()
    try: r = c.check(it, .1, {"status": "securable", "min_results": 5}, lambda s: print("   ..", s))
    except trade.TradeError as e: print("FEHLER", e); break
    s = trade.summarize(r["listings"], p); print("  ", round(time.time() - t, 1), "s", r["total"], r["desc"], "Suchen:", r["searches"])
    if s: print("   ab", s["min"]["amount"], s["min"]["currency"], "bis", s["max"]["amount"], s["max"]["currency"], "Mitte", s["mid"]["amount"], s["mid"]["currency"], "warn", s["warn"], "monoton", [round(p.to_ex(l["amount"], l["currency"]) or -1) for l in r["listings"]])
