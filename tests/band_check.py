"""Sind die Vergleichswaffen viel stärker, wird nach ähnlicher DPS gesucht. Nachgebauter Markt, keine echten Anfragen."""
import json
from corpus_check import P, R, text, trade
class Market(trade.Client):
    """Waffen als (DPS, passende Modifier, Preis in ex), gefiltert wie auf der Trade-Seite."""
    age = ""
    def __init__(self, offers): super().__init__("X"); self.offers, self.asked_for = offers, []; self.found = {}; self.memo = {}
    def _request(self, policy, path, body=None):
        if policy == "fetch":
            return {"result": [{"listing": {"price": {"amount": p, "currency": "exalted"}, "indexed": self.age}, "item": {"extended": {k: d for k in trade.DPS + trade.DEFENCE}}}
                               for d, _, p in (self.offers[int(i)] for i in path.split("/fetch/")[1].split("?")[0].split(","))]}
        q = body["query"]; eq = q["filters"]["equipment_filters"]["filters"].values(); rng = max(eq, key=lambda r: r["min"]); need = sum(s.get("value", {}).get("min", 0) for s in q["stats"])
        ids = [str(i) for i, (d, m, p) in sorted(enumerate(self.offers), key=lambda x: x[1][2]) if rng["min"] <= d <= rng.get("max", 1e9) and m >= need]
        self.asked_for.append((rng.get("max"), need)); return {"id": f"s{len(self.asked_for)}", "total": len(ids), "result": ids}
class Rates:
    to_ex = staticmethod(lambda a, c: a)
weapons = [it for x in json.loads((R / "tests/corpus.json").read_text("utf8")) if (x["item"].get("extended") or {}).get("dps")
           and (it := P.parse(text(x["item"]))) and any(m.enabled and m.prop in trade.DPS for m in it.mods)]
main = lambda it: next(m for m in it.mods if m.enabled and m.prop in trade.DPS).value
def run(it, offers):
    c = Market(offers); return c, c.check(it, .1, {}, prices=Rates)
assert len(weapons) >= 15, len(weapons)
extra = []
for it in weapons:
    d = main(it); strong = [(2 * d, 6, 50 + i) for i in range(20)]; equal = [(d * 1.1, 6, 5 + i) for i in range(20)]; few = [(d * 1.05, 0, 3 + i) for i in range(20)]
    c, r = run(it, equal); assert not r["above"] and all(t is None for t, _ in c.asked_for), "unnötige Zusatzsuche"
    c, r = run(it, strong + few)
    keys = [m for m in it.mods if m.enabled and m.key]
    if not keys:
        assert not r["above"] and r["listings"][0]["amount"] == 3 and r["listings"][0]["item"]["extended"]["dps"] < 1.35 * d, (it.title, r["desc"], c.asked_for)
        assert r["relaxed"]
    extra.append(sum(t is not None for t, _ in c.asked_for)); assert extra[-1] <= 2
    c, r = run(it, strong); assert r["above"] and r["listings"][0]["amount"] == 50 and trade.confidence(r, trade.summarize(r["listings"], Rates), Rates)[0] == 1
    c, r = run(it, [(2 * d, 6, 1 + i) for i in range(20)] + few); assert r["above"] and r["listings"][0]["amount"] == 1, "stärkere sind billiger: sie sind der Maßstab"
    m = next(m for m in it.mods if m.enabled and m.prop in trade.DPS); m.manual = d * .5; c, r = run(it, strong + few); assert all(t is None for t, _ in c.asked_for); m.manual = None
print("DPS-Bereich geprüft:", len(weapons), "Waffen, Zusatzsuchen", extra)

armour = [it for x in json.loads((R / "tests/corpus.json").read_text("utf8")) if x["item"].get("rarity") != "Unique" and (it := P.parse(text(x["item"]))).category.startswith("armour")
          and any(m.enabled and m.prop in trade.DEFENCE and m.value >= 10 for m in it.mods)]
assert len(armour) >= 15, len(armour); extra = []
for it in armour:
    m = max((m for m in it.mods if m.enabled and m.prop in trade.DEFENCE), key=lambda m: m.value); d = m.value
    strong = [(2 * d, 9, 50 + i) for i in range(20)]
    c, r = run(it, [(d * 1.1, 9, 5 + i) for i in range(20)]); assert not r["above"] and r["main"] == m.prop and all(t is None for t, _ in c.asked_for)
    c, r = run(it, strong + [(d * 1.05, 9, 60 + i) for i in range(20)]); assert r["above"], "teurer als die stärkeren"
    c, r = run(it, strong); n = sum(t is not None for t, _ in c.asked_for); extra.append(n); assert r["above"] and n == (len(c.plan(it)[0]) == 1 or not c.plan(it)[0][0][1]), c.asked_for      # frische mit allen Werten: nicht lockern
    Market.age = "2020-01-01T00:00:00Z"
    steps, level = c.plan(it)[0], c.plan(it)[1]
    if level + 1 < len(steps):
        need = steps[level + 1][1]; c, r = run(it, strong + [(d * 1.05, need, 3 + i) for i in range(20)])
        assert not r["above"] and r["listings"][0]["amount"] == 3 and need >= 1 and r["relaxed"] and r["exact"], (it.title, r["desc"], c.asked_for)
    Market.age = ""; m.manual = d * .5; c, r = run(it, strong); assert all(t is None for t, _ in c.asked_for); m.manual = None
print("Abwehrwerte geprüft:", len(armour), "Rüstungsteile, höchstens", max(extra), "Zusatzsuche")
