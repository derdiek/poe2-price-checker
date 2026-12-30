"""Anfragen je Item mit nachgebautem Markt, ohne echte Anfragen: Verbrauch, Auswahl der Angebote, gemeinsame Sperre."""
import json, statistics, sys
from collections import Counter
from corpus_check import P, text, R, trade
C = json.loads((R / "tests/corpus.json").read_text("utf8"))

S = trade.Client._sample
for n in range(0, 101):
    ids = list(range(n)); s = S(ids); m = min(n, 20)
    assert len(s) == min(n, 10) and s == sorted(set(s)), (n, s)
    if n: assert s[0] == 0 and s[-1] == m - 1 and s[len(s) // 2] == m // 2 and s[:3] == ids[:3], (n, s)

class Market(trade.Client):
    """Trefferzahl hängt nur davon ab, wie viele Modifier verlangt werden."""
    def __init__(self, hits): super().__init__("X"); self.market, self.n = hits, Counter()
    def _request(self, policy, path, body=None):
        self.n[policy] += 1
        if policy == "fetch":
            return {"result": [{"listing": {"price": {"amount": 1, "currency": "exalted"}}, "item": {}} for _ in path.split("?")[0].split(",")]}
        g = body["query"]["stats"][0]; need = g.get("value", {}).get("min", len(g["filters"]))
        n = self.market(need, len(g["filters"])); return {"id": str(sum(self.n.values())), "total": n, "result": ["x"] * min(n, 100)}
for name, f in (("viele Treffer", lambda k, n: 5000), ("lockern nötig", lambda k, n: 0 if k >= n and n > 2 else 30),
                ("selten", lambda k, n: 4 if k <= 2 else 1), ("nie Treffer", lambda k, n: 0)):
    s, a = [], []
    for r in C:
        c = Market(f); x = c.check(P.parse(text(r["item"])), .1, {}); s.append(c.n["search"]); a.append(sum(c.n.values()))
        assert c.n["fetch"] <= 1 and c.n["search"] <= 3
    print(f"{name:14} Suchen {dict(sorted(Counter(s).items()))}  Anfragen im Mittel {statistics.mean(a):.2f}")

now = [1.8e9]; trade.time.time = lambda: now[0]
l = trade.RateLimiter(); l.penalize("fetch", 600)
try: l.acquire("search"); raise SystemExit("Suche trotz Abrufsperre")
except trade.RateLimited as e: assert e.server
l.allow_probe(); l.acquire("search"); l.update("search", {}); l.acquire("fetch"); l.update("fetch", {}); assert l.locks() is None
l = trade.RateLimiter(); n = 0
try:
    while True: l.acquire("fetch" if n % 2 else "search"); n += 1; now[0] += 1
except trade.RateLimited as e: assert not e.server and n == trade.SHARED[0]
print("Auswahl, gemeinsame Sperre und Gesamtgrenze in Ordnung")

l = trade.RateLimiter(); assert l.left()[0] == 14
for i in range(14):
    n, pause = l.left(); assert n == 14 - i, (i, n)
    l.acquire("search"); l.acquire("fetch"); now[0] += 5
n, pause = l.left(); assert n == 0 and abs(pause - 230) < 1, (n, pause)
now[0] += pause; assert l.left()[0] == 1; now[0] += 300; assert l.left()[0] == 14
l.rules["search"] = [(5, 10), (14, 60), (29, 300), (299, 21600)]; l.hits["search"] = [now[0] - 400] * 297
assert l.left()[0] == 2 and l.left()[1] > 21000                     # langes Fenster fast voll
print("Anzeige der freien Prüfungen in Ordnung")
