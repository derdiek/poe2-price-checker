"""Item-Suche im Tool: Namen, gültige Modifier, Suchanfrage und Fenster. Ohne Anfrage an die Trade-Seite."""
import json, sys, time, urllib.parse
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); sys.stdout.reconfigure(encoding="utf8")
from pricecheck import app, finder, i18n, trade
from pricecheck.item import Parser
from pricecheck.system import win
i18n.set_language("de"); D = finder.Data(); C = trade.Client
name = lambda q: D.by_name(D.find(q)[0])
def query(t, picks=(), props={}, need=None, **k):
    it = finder.build(t, list(picks), props, **k); mods = it.mods
    return it, C.build_query(None, it, mods, len([m for m in mods if m.kind != "prop"]), .1, {"status": "securable"})
def pick(t, words, side=None, tier=None):
    p = D.pick(next(i for s, g in D.groups(t, words) for i in g if side in (None, s)))
    p.set_tier(tier) if tier is not None else None
    return p
# Unique mit eigenen Modifiern, beide Sprachen finden es
for q in ("heart of the well", "Herz des Abgrunds"): assert name(q).name == "Heart of the Well"
t = name("heart of the well"); assert t.base == "Diamond" and t.color == "unique" and len(t.mods) > 50
it, q = query(t); assert q["name"] == "Heart of the Well" and q["type"] == "Diamond" and q["filters"]["misc_filters"]["filters"]["corrupted"]["option"] == "false"
# Itemart: nur gültige Modifier, Stufe setzt den Grenzwert genau, ohne Abschlag
n = lambda c: next(i for i, x in enumerate(D.classes) if x[0] == c)
boots, ring = D.by_class(n("Boots")), D.by_class(n("Rings"))
assert D.groups(boots, "movement speed") and not D.groups(ring, "movement speed") and boots.props == ("ar", "ev", "es")
p = pick(boots, "movement speed", 0, 0); it, q = query(boots, [p])
assert q["filters"]["type_filters"]["filters"]["category"]["option"] == "armour.boots" and "type" not in q
best = D.mods[D.mods.index(p.row)][3][0][1]; assert q["stats"][0]["filters"][0]["value"] == {"min": best[0]} and it.mods[0].tier == 1, q
p.parts[0].must = True; p.parts[0].limit = None; it, q = query(boots, [p]); assert q["stats"][0]["value"] == {"min": 1} and "value" not in q["stats"][0]["filters"][0]
# verderbter Modifier: Filter „nicht verderbt“ fällt weg
it, q = query(ring, [pick(ring, "", 2)]); assert it.corrupted and "misc_filters" not in q["filters"]
# Basis mit Namen, Waffenwerte, Währung, Gemme, Juwel ohne Basis
b = D.by_name(next(x for x in D.find("warmonger bow") if x[0] == "Warmonger Bow")); it, q = query(b, props={"dps": 300}); assert q["type"] == "Warmonger Bow" and q["filters"]["equipment_filters"]["filters"] == {"dps": {"min": 300}}
it, q = query(name("divine orb")); assert q["type"] == "Divine Orb" and not it.category and it.rarity == "Currency"
g = D.by_name(next(x for x in D.find("spark") if x[0] == "Spark")); it, q = query(g, gem_level=19); assert g.gem and q["filters"]["misc_filters"]["filters"]["gem_level"] == {"min": 19}
j = D.by_class(n("Jewels")); it, q = query(j, [D.pick(j.mods[0])]); assert q["type"] == j.base == "Ruby"
# jeder Name und jede Itemart lässt sich öffnen, jeder Modifier ergibt eine Anfrage
for x, *_ in D.names: query(D.by_name(x))
for c, x in enumerate(D.classes):
    for v in range(len(x[4])):
        t = D.by_class(c, v)
        for i in t.mods:
            r = D.pick(i); r.set_tier(0); it, _ = query(t, [r]); assert it.mods and all(m.ids for m in it.mods), (x[0], r.row)
# Fenster
a = app.App(hotkeys=False); a.parser = Parser(trade.reference("stats"), trade.reference("items")); a.client = C("Standard"); got, urls = [], []
a.search = lambda **k: got.append((a.item, k)); win.open_url = urls.append
f = a.finder; f.open(); a.root.update()
f.search(); assert not got and f.note.cget("text")
f.name.insert(0, "heart of the"); f._typed(type("E", (), {"keysym": "e"})); assert f.list.get(0).strip().startswith(("Herz des Abgrunds", "Heart of the Well")); f._take(); a.root.update()
assert f.target.name == "Heart of the Well" and len(f.rows.winfo_children()) > 50
f.search(); assert got[-1][0].name == "Heart of the Well" and got[-1][1] == {"exact": True} and a.finder.result.visible and not a.overlay.visible; f.result.hide()
f.kind.current(n("Boots")); f._kind_changed(); f.search(); assert len(got) == 1                # ohne Haken passt jedes Item
def tick(words, side=0):
    i = next(i for s, g in D.groups(f.target, words) for i in g if s == side and i not in f.picks)
    f.filter.delete(0, "end"); f.filter.insert(0, words); f._fill()
    c = next(w for w in f.rows.winfo_children() if w.winfo_class() == "Checkbutton" and w.cget("text").startswith(f.data.title(i).replace("\n", " / ")))
    c.invoke(); a.root.update(); return i
i = tick("movement speed"); assert i in f.picks; f.search(); assert len(got) == 2 and len(got[-1][0].mods) == 1
count = 1
for side in (0, 1) * 12:
    before = len(f.picks); tick("", side); count += len(f.picks) > before
it = f.item(); assert C.fits(it, it.mods) and count < 20 and "Trade" in f.note.cget("text") or "trade" in f.note.cget("text")     # Grenze greift
f.search(web=True); q = json.loads(urllib.parse.unquote(urls[0].split("?q=")[1]))["query"]; assert q["filters"]["type_filters"]["filters"]["category"]["option"] == "armour.boots"
f.kind.current(n("Rings")); f._kind_changed(); assert i not in f.picks and f.note.cget("text")        # ungültige fallen weg, mit Hinweis
assert f.result._verdict({"relaxed": False}, {}) is None
a.root.destroy()
# Unique: alle festen Modifier mit Bereich sind angehakt, gesucht wird nur Eingegrenztes
v = name("ventor's gamble"); assert len(v.sure) == 6 and not name("heart of the well").sure and all(D.mods[i][3][0][1][0] != D.mods[i][3][0][1][1] for i in v.sure)
a = app.App(hotkeys=False); a.parser = Parser(trade.reference("stats"), trade.reference("items")); a.client = C("Standard"); got = []; a.search = lambda **k: got.append(a.item)
f = a.finder; f.open(); f._show(v); a.root.update(); assert set(f.picks) == set(v.sure) and not f.item().mods
f.search(); assert got and got[-1].name == "Ventor's Gamble"
def put(k, text, words="to maximum life"):
    i = next(i for s, g in D.groups(v, words) for i in g if s == 3); n = next(int(w.grid_info()["row"]) for w in f.rows.winfo_children() if w.winfo_class() == "Checkbutton" and w.grid_info()["column"] == 0 and w.cget("text") == D.title(i))
    b = next(w for w in f.inputs[n] if w.winfo_class() == "Entry" and w.grid_info()["column"] == 2 + k); old = b.get(); b.delete(0, "end"); b.insert(0, text); b.event_generate("<KeyRelease>", keysym="1"); f._typed_value(f.picks[i].parts[0], k, b, True); return old
assert put(0, "50") == "0" and put(1, "70") == "80"; it = f.item(); assert [(m.manual, m.other) for m in it.mods] == [(50, 70)] and "50–70" in (it.mods[0].shown or it.mods[0].text), it.mods
q = C.build_query(None, it, it.mods, 1, 0, {}); assert q["stats"][0]["filters"][0]["value"] == {"min": 50, "max": 70}
put(0, "0"); it = f.item(); assert it.mods[0].manual is None and it.mods[0].other == 70 and C.build_query(None, it, it.mods, 1, 0, {})["stats"][0]["filters"][0]["value"] == {"max": 70}
put(1, "80"); assert not f.item().mods; put(0, "-5", "rarity"); assert f.item().mods[0].manual == -5 and "-5" in f.item().mods[0].text
f._show(name("headhunter")); assert len(f.picks) == 3 and "nicht haben" not in f.note.cget("text"); f.kind.current(n("Boots")); f._kind_changed(); assert not f.picks; a.root.destroy()
# Ablauf der Suche: alles Gewählte zuerst, die zehn billigsten, gelockert wird nur ganz ohne Treffer
p, p2, p3 = (pick(boots, w, s, 2) for w, s in (("movement speed", 0), ("fire resistance", 1), ("cold resistance", 1)))
def market(totals):
    c = C("Standard"); asked = []; totals = iter(totals)
    def search(q):
        asked.append(q); k = next(totals); return {"id": f"x{len(asked)}", "total": k, "result": [str(i) for i in range(min(k, 100))]}
    c._search = search; c._request = lambda pol, path, body=None: {"result": [{"listing": {"price": {"amount": int(i) + 1, "currency": "exalted"}}, "item": {"typeLine": "X", "baseType": "X", "ilvl": 1}}
                                                                             for i in path.split("fetch/")[1].split("?")[0].split(",")]}
    it, _ = query(boots, [p, p2, p3]); r = c.check(it, .1, {"status": "securable", "exact": True}); return r, asked
r, asked = market([3]); assert len(asked) == 1 and not r["relaxed"] and len(r["listings"]) == 3
r, asked = market([5000]); assert len(asked) == 1 and [l["amount"] for l in r["listings"]] == list(range(1, 11))
r, asked = market([0, 40]); assert len(asked) == 2 and r["relaxed"] and r["total"] == 40

# Welcher Modifier macht es teuer? Ohne den ersten kostet es ein Zehntel
a = app.App(hotkeys=False); a.parser = Parser(trade.reference("stats"), trade.reference("items")); a._startup = None
end = time.time() + 30
while time.time() < end and not (a.client and a.prices and a.prices.data.get("divine")): a.root.update(); time.sleep(.02)
p.parts[0].must = False; p.set_tier(2); it, _ = query(boots, [p, p2, p3]); move = p.parts[0].ids[0]; c, asked = a.client, []
def search(q):
    asked.append(q); ids = json.dumps(q); return {"id": "dear" if move in ids else "low", "total": 12, "result": [str(i) for i in range(12)]}
c._search = search; c.memo.clear(); c.limiter.left = lambda: (9, 0)
c._request = lambda pol, path, body=None: {"result": [{"listing": {"price": {"amount": 100 if "query=dear" in path else 10, "currency": "exalted"}}, "item": {"typeLine": "X", "baseType": "X", "ilvl": 1}}] * 3}
def wait(u):
    end = time.time() + 15
    while time.time() < end and not u(): a.root.update(); time.sleep(.02)
    assert u()
a.item = it; a.finder.result.show_item(it, None); a.search(exact=True); wait(lambda: a.history[0]["kind"] == "result")
from pricecheck.item import Mod
assert app.App.comparable(finder.build(boots, [], {"ar": 1, "es": 200}).mods)[0].prop == "es"
texts = lambda: [str(w.cget("text")) for w in a.finder.result.parts.winfo_children() if w.winfo_class() in ("Label", "Button")]
assert len(asked) == 1 and len(a.finder.result.parts.winfo_children()) == 2
a.compare_mods(a.history[0]); wait(lambda: not a.history[0]["data"]["without"]["left"] and len(texts()) > 9)
assert len(asked) == 4 and "−90%" in texts() and texts()[2].endswith("10 ex") and i18n.t("gleich") in texts(), texts()
steps = it.mods[0].steps; assert 1 <= len(steps) <= 3 and all(v < it.mods[0].manual for _, v in steps) and not pick(boots, "movement speed").parts[0].limit
n = len(asked); a.compare_tiers(a.history[0], it.mods[0]); wait(lambda: not a.history[0]["data"]["tiers"]["left"]); assert len(asked) == n + len(steps) and it.mods[0].manual > steps[0][1]
sent = [f["value"]["min"] for q in asked[n:] for s in q["stats"] for f in s["filters"] if f["id"] == move]; assert sent == [v for _, v in steps], sent
a.finder.result._lower(it.mods[0], steps[0][1]); wait(lambda: a.history[0]["kind"] == "result" and a.history[0]["data"].get("before")); assert it.mods[0].manual == steps[0][1] and a.history[0]["data"]["before"][0] == "100 ex"
a.finder.result._leave_out(it.mods[0]); wait(lambda: a.history[0]["kind"] == "result" and a.history[0]["data"].get("before"))
assert not it.mods[0].enabled and a.history[0]["data"]["before"][0] == "100 ex" and "100 ex" in a.finder.result.info.cget("text")
c.limiter.left = lambda: (0, 9); n = len(asked); a.compare_mods(a.history[0]); wait(lambda: a.history[0]["data"]["without"]["note"]); assert len(asked) == n       # Limit: keine Anfrage
# Aufklappen: das Hauptfenster bleibt an seinem Platz, Ergebnis und Auswahl bleiben gleich, Strg+E nutzt weiter das Preisfenster
f = a.finder; assert f.visible and f.result.visible and not a.overlay.visible; f.result._search(); f.result.hide(); assert not f.result.visible and f.visible
f.hide(); a.root.update(); a.root.geometry("+1000+80"); a.root.update(); x, w = a.main.winfo_rootx(), a.root.winfo_width(); f.toggle(); a.root.update(); assert abs(a.main.winfo_rootx() - x) < 3 and a.root.winfo_width() > w + 600, (x, a.main.winfo_rootx())
f.toggle(); a.root.update(); assert abs(a.main.winfo_rootx() - x) < 3 and a.root.winfo_width() == w
real = a.parser.parse("Item Class: Boots\nRarity: Rare\nTest\nRough Greaves\n--------\n+50 to maximum Life"); a.item = real; assert a.view is a.overlay; a.item = it; assert a.view is f.result
f._show(boots); q = pick(boots, "movement speed", 0, 2); k = D.mods.index(q.row); f.picks = {k: q}; f._fill(); f.search(); f.result.rows[0][2].delete(0, "end"); f.result.rows[0][2].insert(0, "10"); f.result._search(); assert f.picks[k].parts[0].limit == 10
f.result.rows[0][1].set(False); f.result._search(); assert not f.picks
a.root.destroy(); print("Item-Suche-Prüfung bestanden")
