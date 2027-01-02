"""Items mit sehr vielen Modifiern: die Suche muss ohne Anmeldung erlaubt bleiben. Keine echten Anfragen."""
import sys, tempfile
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R), str(R / "tests")]; sys.stdout.reconfigure(encoding="utf8")
from corpus_check import P, trade
ROLLS = [("+{}({}) to Accuracy Rating", 9, "0-60"), ("+{}({}) to maximum Life", 27, "0-60"), ("+{}({}) to maximum Mana", 18, "0-40"),
         ("{}({})% increased Rarity of Items found", 1, "0-20"), ("{}({})% increased Critical Hit Chance", 27, "0-30"),
         ("+{}({}) to Strength", 8, "0-20"), ("+{}({}) to Dexterity", 4, "0-20"), ("+{}({}) to Intelligence", 0, "0-20"),
         ("+{}({})% to Fire Resistance", 7, "0-20"), ("+{}({})% to Cold Resistance", 7, "0-20"), ("+{}({})% to Lightning Resistance", 1, "0-20"),
         ("{}({}) Life Regeneration per second", 5.4, "0-6")]
HEAD = "Item Class: Helmets\nRarity: {}\n{}\nGuarded Helm\n--------\nArmour: 58\nEvasion Rating: 43\nEnergy Shield: 3\n--------\nItem Level: 76\n--------\n"
def item(rarity="Unique", name="Erian's Cobble"):
    return P.parse(HEAD.format(rarity, name) + "\n".join('{ Unique Modifier }\n' + a.format(v, r) for a, v, r in ROLLS))
class Fake(trade.Client):
    """Trade-Seite, die wie die echte zu umfangreiche Suchen ablehnt; hits: Treffer je Mindestzahl."""
    def __init__(self, hits): self.lock = __import__("threading").Lock(); self.hits, self.sent = hits, []; self.league = "x"; self.limiter = self; self.asked = 0
    def wait_time(self, p): return 0
    def _search(self, q):
        if self._cost(q) - 10 * ("trade_filters" not in q["filters"]) > 100: raise trade.TooComplex("komplex")
        s = q["stats"][0]; self.sent.append((len(s["filters"]), s.get("value", {}).get("min", 0))); n = self.hits(*self.sent[-1])
        return {"id": "x", "total": n, "result": ["x"] * (n if item_hits else 0)}
    def _fetch(self, r, count=None): return [dict(x) for x in item_hits]
item_hits = []
i = item(); assert len(i.mods) >= 12 and not i.unknown, i.unknown
assert abs(next(m for m in i.mods if "Critical" in m.text).roll - .9) < .01
for hits, sent, desc in ((lambda n, k: 40 if n else 200, [(6, 3)], "mindestens 3"), (lambda n, k: 0 if n else 55, [(6, 3), (0, 0)], "nur nach dem Namen")):
    c = Fake(hits); r = c.check(item(), .1, {}); print(r["desc"], c.sent, r["total"], "fehlend", r["missed"]); assert c.sent == sent and r["desc"].startswith(desc)
best = [m.text for m in trade.Client.plan(c, i)[0][0][0]]; print(best); assert any("Critical" in b for b in best) and not any("Intelligence" in b or "Lightning" in b for b in best)
c = Fake(lambda n, k: 50); i = item(); [setattr(m, "enabled", "maximum Life" in m.text) for m in i.mods]; r = c.check(i, .1, {}); assert c.sent == [(1, 1)], c.sent     # eigene Auswahl bleibt
# Seltene Items: zuerst alle Werte, gelockert nur ohne Treffer oder wenn alle davon über 3 Tage stehen
from datetime import datetime, timedelta, timezone
def offer(days, amount, i): return {"amount": amount, "currency": "exalted", "indexed": (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(), "name": "x", "ilvl": 1, "item": {"id": i}, "account": "a"}
class Rare(Fake):
    """offers: Angebote je Mindestzahl"""
    def __init__(self, offers): super().__init__(lambda n, k: len(offers(k))); self.offers = offers
    def _search(self, q): r = super()._search(q); return {**r, "id": str(self.sent[-1][1]), "result": ["x"] * r["total"], "k": self.sent[-1][1]}
    def _fetch(self, r, count=None): return self.offers(r["k"])
rare = lambda: item("Rare", "Doom Crown"); low = [offer(0, 1, f"l{i}") for i in range(9)]; new, aged = offer(1, 300, "n"), offer(9, 200, "o")
c = Rare(lambda k: [new] if k == 5 else low + [new]); r = c.check(rare(), .1, {}); assert len(c.sent) == 1 and r["listings"] == [new] and not r["relaxed"] and not r["exact"] and not r["no_exact"] and r["missed"] == 0
c = Rare(lambda k: [aged, new] if k == 5 else low); r = c.check(rare(), .1, {}); assert len(c.sent) == 1 and r["listings"] == [aged, new]               # eins davon ist frisch
c = Rare(lambda k: [aged] if k == 5 else low + [aged]); r = c.check(rare(), .1, {}); assert [k for _, k in c.sent] == [5, 4] and r["exact"] == [aged] and r["listings"][0]["amount"] == 1 and r["relaxed"] and len(r["wanted"]) >= 5
c = Rare(lambda k: [aged]); r = c.check(rare(), .1, {}); assert r["listings"] == [aged] and not r["exact"] and not r["relaxed"], c.sent              # lockern bringt nichts Neues
c = Rare(lambda k: [] if k == 5 else low); r = c.check(rare(), .1, {}); assert [k for _, k in c.sent] == [5, 4] and r["no_exact"] and r["relaxed"] and not r["exact"]
c = Rare(lambda k: []); r = c.check(rare(), .1, {}); assert len(c.sent) == 3 and not r["listings"]
item_hits = [new]; c = Fake(lambda n, k: 50); r = c.check(item("Rare", "Doom Crown"), .1, {}); item_hits = []; print("Selten:", r["desc"], c.sent); assert c.sent[0][0] >= 3 and len(c.sent) == 1 and r["total"] == 50 and len([m for m in r["used"] if m.kind != "prop"]) == 5
# Ergebnis nennt genau die gesuchten Werte
c = Fake(lambda n, k: 0 if n else 55); r = c.check(item(), .1, {}); assert r["used"] == []
c = Fake(lambda n, k: 40 if n else 200); r = c.check(item(), .1, {}); assert len(r["used"]) == 5
for m in (i := item()).mods: m.enabled = any(m is u or m.text == u.text for u in r["used"])
c = Fake(lambda n, k: 0 if n and k > 3 else 7 if n else 200); r = c.check(i, .1, {"exact": True}); print("Von Hand:", r["desc"], c.sent); assert c.sent[0] == (6, 5) and r["desc"].startswith("mindestens 3")
print("Komplex-Prüfung bestanden")
