"""Link zu einem einzelnen Angebot: an echten Items, mit Sonderzeichen im Kontonamen und ohne Verkäufer."""
import json, urllib.parse
from corpus_check import R, trade
c = trade.Client.__new__(trade.Client); c.league = "Conquerors of Wraeclast"; n = 0
for x in json.loads((R / "tests/corpus.json").read_text("utf8")):
    it = x["item"]; o = {"amount": 2.5, "currency": "divine", "ilvl": it.get("ilvl"), "item": it, "account": "Test & Ä#1234"}
    u = c.offer_url(o, "any"); p = urllib.parse.urlsplit(u); assert p.fragment == "" and p.path.endswith("/Conquerors%20of%20Wraeclast")
    q = json.loads(urllib.parse.parse_qs(p.query, strict_parsing=True)["q"][0])["query"]; t = q["filters"]["trade_filters"]["filters"]
    assert t == {"account": {"input": "Test & Ä#1234"}, "price": {"option": "divine", "min": 2.5, "max": 2.5}} and q["status"]["option"] == "any"
    assert q["type"] == it["baseType"] and q.get("name") == (it["name"] if it.get("rarity") == "Unique" else None), q; n += 1
    assert "price" not in urllib.parse.unquote(c.offer_url({**o, "currency": "wisdom"})).split('"sort"')[0] and c.offer_url({**o, "account": ""}) is None
print("Angebots-Links geprüft:", n)
