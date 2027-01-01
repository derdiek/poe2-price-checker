"""Zufällig gewählte Modifier wie "Grants Lesser Assault Affinity(...)" auf Pale Sovereign's Demand, englisch und deutsch."""
import json
from corpus_check import P, R, trade
from pricecheck import compare as c
L = json.loads((R / "pricecheck/seed/stats.json").read_text("utf8"))["result"]
EN = {e["text"]: e["id"] for g in L if g["id"] == "explicit" for e in g["entries"] if "Affinity" in e["text"]}
DE = {en: de for de, en in __import__("re").findall(r'"(Gewährt: [^"]*Affinität[^"]*)"[^"]*"(Grants [^"]*Affinity)"', (R / "pricecheck/seed/de.json").read_text("utf8"))}
head = "{} Jewels\nRarity: Unique\nPale Sovereign's Demand\nDiamond\n--------\nItem Level: 82\n--------\n"
def en(mods, dots="(...)"): return head.format("Item Class:") + "\n".join("{ Unique Modifier }\n" + m + dots + " — Unscalable Value" for m in mods)
def de(mods): return ("Gegenstandsklasse: Juwelen\nSeltenheit: Einzigartig\nPale Sovereign's Demand\nDiamant\n--------\nGegenstandsstufe: 82\n--------\n"
                      + "\n".join("{ Einzigartiger Modifikator }\n" + DE[m] + "(...) — Nicht skalierbarer Wert" for m in mods))
SEEN = ["Grants Lesser Assault Affinity", "Grants Moderate Enhancement Affinity", "Grants Greater Molten Affinity"]
ITEMS = [en(SEEN), en(SEEN, "(…)"), en(SEEN, ""), de(SEEN)]
if __name__ == "__main__":
    assert len(EN) == 97 and len(DE) == 97, (len(EN), len(DE))
    for t in (ITEMS[0], ITEMS[1], ITEMS[3]):
        i = P.parse(t); assert not i.unknown and [m.enabled for m in i.mods] == [True] * 3 and i.base == "Diamond", (i.unknown, [(m.text, m.enabled, m.note) for m in i.mods])
        mods, need, _ = trade.Client.plan(trade.Client.__new__(trade.Client), i)[0][0]; q = trade.Client.build_query(None, i, mods, need, .1, {})
        assert need == 3 and [f["id"] for f in q["stats"][0]["filters"]] == [EN[m] for m in SEEN] and trade.Client._cost(q) <= 95, q
    assert P.parse(ITEMS[3]).mods[0].shown == DE[SEEN[0]], P.parse(ITEMS[3]).mods[0]
    assert not any(m.enabled for m in P.parse(ITEMS[2]).mods)               # ohne (...) bleibt es ein fester Wert
    names = list(EN)
    for k in range(0, 97, 3):
        for f in (en, de):
            i = P.parse(f(names[k:k + 3])); assert not i.unknown and [m.ids[0] for m in i.mods] == [EN[n] for n in names[k:k + 3]], (names[k:k + 3], i.unknown)
    w = c.snapshot(P.parse(ITEMS[0]).mods, .1)                              # Angebote: mit und ohne Auswahlnummer in der Kennung
    for cut in (False, True):
        raw = {"explicitMods": [{"description": m, "hash": "stat." + (EN[m].split("|")[0] if cut else EN[m])} for m in SEEN[:2] + ["Grants Greater Assault Affinity"]]}
        assert c.matches(w, raw, P.stats) == (2, 3), c.compare(w, raw, P.stats)
    print("Affinity-Prüfung bestanden: 97 Modifier, englisch und deutsch")
