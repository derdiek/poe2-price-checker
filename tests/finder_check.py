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
# Guide mit besonderen Suffixen: Conquerors (zwei Zeilen) und Essenz
GALE = """GALE BEAK|GREATSWORD|TWO HAND SWORD: ITEM LEVEL 77|QUALITY: +20%|CAN HAVE 1 ADDITIONAL CRAFTED MODIFIER|20% INCREASED PHYSICAL DAMAGE|GRANTS SKILL: LEVEL 17 BLOOD POOL|25% INCREASED MELEE STRIKE RANGE WITH THIS WEAPOS
YOUR SAND DISKS ARE VAMPIRIC|TRIGGER BLOOD POOL WHEN YOUR SAND DISKS EXPIRE|120% INCREASED PHYSICAL DAMAGE|+97 TO ACCURACY RATING|ADDS 32 TO 54 PHYSICAL DAMAGE|+3 TO LEVEL OF ALL ATTACK SKILLS""".replace("\n", "|").split("|")
sw = D.by_class(n("Two Hand Swords")); got, left, _ = D.guide(sw, [GALE]); got = {D.mods[i][2][0][0]: (D.mods[i][0], v) for i, v in got.items()}
assert got == {"#% increased Physical Damage": (0, 120), "+# to Accuracy Rating": (0, 97), "Adds # to # Physical Damage": (0, 43), "Your Sand Disks are Vampiric": (1, None), "+# to Level of all Attack Skills": (1, 3)}, got
assert left == ["#% increased Melee Strike Range with this weapon"], left
assert not finder.same_words("# to level of all attack skills", "# to level of all trap skills") and finder.same_words("melee strike rance", "melee strike range")
bo = D.by_class(n("Boots")); got = D.guide(bo, [["Boots", "18% increased Mana Cost Efficiency"]])[0]; assert list(got.values()) == [18] and set(got) <= set(bo.mods) and not set(got) & set(D.by_class(n("Boots")).mods), got
# Zwei Zeilen ohne Zahl sind ein Modifier: ein Suchwert, ein Kästchen
vamp = next(i for i in D.by_class(n("Two Hand Swords")).mods if D.mods[i][2][0][0] == "Your Sand Disks are Vampiric"); vp = D.pick(vamp); assert [p.twin for p in vp.parts] == [False, True]
assert [m.ids for m in finder.build(sw, [vp], {}).mods] == [vp.parts[0].ids]; vp.parts[0].must = True; assert finder.build(sw, [vp], {}).mods[0].key
HELM = """Item Class: Helmets
Rarity: Rare
Rift Glance
Brigand Mask
--------
Evasion Rating: 163
Energy Shield: 50
--------
Item Level: 75
--------
{ Prefix Modifier "a" (Tier: 7) }
+58(40-59) to maximum Life
{ Prefix Modifier "b" (Tier: 3) }
+91(90-104) to maximum Mana
{ Prefix Modifier "c" (Tier: 1) }
19(16-19)% increased Rarity of Items found
{ Suffix Modifier "d" (Tier: 2) }
+39(36-40)% to Cold Resistance
{ Suffix Modifier "e" (Tier: 1) }
+2 to Level of all Minion Skills"""
# Helm mit fester Basis, fünf Werten und drei Pflichtwerten passt in eine Suche
he = D.by_class(*(x := D.names_of("Brigand Mask")[0])[5:7], x); hp = []
for w, side, v, must in (("maximum life", 0, 52, 0), ("maximum mana", 0, 81, 0), ("rarity of items", 0, 17, 1), ("cold resistance", 1, 35, 1), ("all minion skills", 1, 2, 1)):
    i = next(i for i in he.mods if D.mods[i][0] == side and len(D.mods[i][2]) == 1 and w in D.mods[i][2][0][0].lower()); p = D.pick(i); p.parts[0].limit, p.parts[0].must = v, bool(must); hp.append(p)
it = finder.build(he, hp, {}); assert trade.Client.fits(it, it.mods); q = trade.Client.build_query(None, it, it.mods, 4, 0, {})
assert q["type"] == "Brigand Mask" and [(s["value"]["min"], len(s["filters"])) for s in q["stats"]] == [(3, 3), (1, 2)], q["stats"]
assert all(trade.Client._cost(trade.Client.build_query(None, it, m, k, 0, {})) <= 95 for m, k, _ in trade.Client.plan(trade.Client.__new__(trade.Client), it)[0])
# „Möglich“ zeigt die höchste Summe aus mehreren Modifiern, die Stufen bleiben einzeln
sw = D.by_class(n("Two Hand Swords")); p = pick(sw, "increased physical damage", 0).parts[0]; assert D.possible(sw, p) == (40, 258) and p.span == (40, 179), D.possible(sw, p)
p = pick(sw, "attack speed", 1).parts[0]; assert D.possible(sw, p) == (5, 28); assert D.possible(name("ventor's gamble"), D.pick(name("ventor's gamble").sure[0]).parts[0])
assert all(len(v) == 6 and all(x > 0 for x in v[5].values()) for c in D.classes for v in c[4])
# Fenster
a = app.App(hotkeys=False); a.parser = Parser(trade.reference("stats"), trade.reference("items")); a.client = C("Standard"); got, urls = [], []
a.search = lambda **k: got.append((a.item, k)); win.open_url = urls.append
f = a.finder; a.root.update(); assert f.win.winfo_ismapped()
f.search(); assert not got and f.note.cget("text"), (got, f.target, f.note.cget("text"))
f.name.insert(0, "heart of the"); f._typed(type("E", (), {"keysym": "e"})); assert f.list.get(0).strip().startswith(("Herz des Abgrunds", "Heart of the Well")); f._take(); a.root.update()
assert f.target.name == "Heart of the Well" and not f.picks and not f.more.size() and not f.opened()
f.plus.invoke(); a.root.update(); assert f.opened() and f.more.size() > 50; f._escape(); assert not f.opened()
f.search(); assert got[-1][0].name == "Heart of the Well" and got[-1][1] == {"exact": True} and a.finder.result.visible and not a.overlay.visible; f.result.hide()
f.kind.current(n("Boots")); f._kind_changed(); auto = {D.title(i) for i in f.picks}; assert len(auto) == 2 and all(p.auto for p in f.picks.values()) and "★" in f.note.cget("text"), auto
f.kind.current(n("Rings")); f._kind_changed(); assert len(f.picks) == 2 and {D.title(i) for i in f.picks} != auto and "nicht haben" not in f.note.cget("text")       # Vorauswahl wechselt still mit
f.picks.popitem(); f._variant_changed(); assert len(f.picks) == 1                              # Abgewähltes kommt nicht zurück
for c, x in enumerate(D.classes):                                                              # jeder Name in der Liste passt zu einem echten Modifier
    a1, b1 = D.popular(D.by_class(c)); it = finder.build(D.by_class(c), [D.pick(i) for i in a1], {}); assert len(a1) <= 2 and C.fits(it, it.mods) and (a1 or b1 or x[2] in ("map.waystone", "sanctum.relic", "jewel")), x[0]
    want = finder.popular(x[2]); assert len(a1) == len(want[0]), (x[0], want[0]); print("beliebt", x[0], len(a1), len(b1))
f.kind.current(n("Boots")); f._kind_changed(); f.picks.clear(); f._fill(); f.search(); assert len(got) == 1                # ohne Haken passt jedes Item
def tick(words, side=0):
    i = next(i for s, g in D.groups(f.target, words) for i in g if s == side and i not in f.picks)
    f.toggle(True); f.filter.insert(0, words); f._list(); k = f.choice.index(i); assert f.more.get(k).strip().startswith(D.title(i).replace("\n", " / "))
    f._add_at(f.choice.index(None)); f._add_at(k); a.root.update(); assert f.opened() and (i not in f.picks or i not in f.choice and i in f.inputs); return i
i = tick("movement speed"); assert i in f.picks; f.search(); assert len(got) == 2 and len(got[-1][0].mods) == 1
count = 1
for side in (0, 1) * 12:
    before = len(f.picks); tick("", side); count += len(f.picks) > before
it = f.item(); assert C.fits(it, it.mods) and count < 20 and "Trade" in f.note.cget("text") or "trade" in f.note.cget("text")     # Grenze greift
f.remove(i); assert i not in f.picks and i in f.choice and i not in f.inputs; tick("movement speed"); assert i in f.picks or f.note.cget("text")
need = f.rows.winfo_reqheight(); assert f.canvas.winfo_height() <= need and f.more.winfo_height() > 80 and f.more.winfo_rooty() + f.more.winfo_height() <= f.win.winfo_rooty() + f.win.winfo_height(), (need, f.canvas.winfo_height(), f.more.winfo_height())
f.search(web=True); q = json.loads(urllib.parse.unquote(urls[0].split("?q=")[1]))["query"]; assert q["filters"]["type_filters"]["filters"]["category"]["option"] == "armour.boots"
f.kind.current(n("Rings")); f._kind_changed(); assert i not in f.picks and f.note.cget("text")        # ungültige fallen weg, mit Hinweis
assert f.result._verdict({"relaxed": False}, {}) is None
a.root.destroy()
# Unique: alle festen Modifier mit Bereich sind angehakt, gesucht wird nur Eingegrenztes
v = name("ventor's gamble"); assert len(v.sure) == 6 and not name("heart of the well").sure and all(D.mods[i][3][0][1][0] != D.mods[i][3][0][1][1] for i in v.sure)
a = app.App(hotkeys=False); a.parser = Parser(trade.reference("stats"), trade.reference("items")); a.client = C("Standard"); got = []; a.search = lambda **k: got.append(a.item)
f = a.finder; f._show(v); a.root.update(); assert set(f.picks) == set(v.sure) and not f.item().mods
f.search(); assert got and got[-1].name == "Ventor's Gamble"
def put(text, words="to maximum life"):
    i = next(i for s, g in D.groups(v, words) for i in g if s == 3);
    b = next(w for w in f.inputs[i] if w.winfo_class() == "Entry"); old = b.get(); b.delete(0, "end"); b.insert(0, text); f._typed_value(f.picks[i].parts[0], b, True); return old
assert put("50") == "0"; it = f.item(); assert [m.manual for m in it.mods] == [50] and "50" in (it.mods[0].shown or it.mods[0].text), it.mods
q = C.build_query(None, it, it.mods, 1, 0, {}); assert q["stats"][0]["filters"][0]["value"] == {"min": 50}
put("0"); assert not f.item().mods; put("-5", "rarity"); assert f.item().mods[0].manual == -5 and "-5" in f.item().mods[0].text
f._show(name("headhunter")); assert len(f.picks) == 3 and "nicht haben" not in f.note.cget("text"); f.kind.current(n("Boots")); f._kind_changed(); assert all(p.auto for p in f.picks.values()); a.root.destroy()
r = D.pick(next(i for i in range(len(D.mods)) if D.pick(i).parts[0].lower and D.pick(i).parts[0].span[0] != D.pick(i).parts[0].span[1])).parts[0]
r.least = 20; assert r.limit == -20 and r.least == 20 and 0 < r.shown_span[0] < r.shown_span[1]; r.least = None; assert r.limit is None
# Kopiertes Item oben einfügen
a = app.App(hotkeys=False); a.parser = Parser(trade.reference("stats"), trade.reference("items")); a.client = C("Standard"); a.cfg["discount"] = 10; f = a.finder; clip = [""]; win.get_clipboard = lambda: clip[0]
BOOTS = "Item Class: Boots\nRarity: Rare\nTest Track\nRough Greaves\n--------\nArmour: 100\n--------\nItem Level: 80\n--------\n30% increased Movement Speed\n+80 to maximum Life\n+35% to Fire Resistance\n+33% to Cold Resistance\n10% increased Light Radius"
clip[0] = "Headhunter"; assert f.paste() is None and not f.target                      # ein Name wird normal eingefügt
clip[0] = BOOTS; assert f.paste() == "break" and f.target.category == "armour.boots"; it = f.item(); by = {m.text: m.manual for m in it.mods}
assert sorted(by.values()) == [27, 29, 31, 72, 108], by       # Rüstung auf 20 % Qualität gerechnet
assert next(m for m in it.mods if "Movement" in m.text).key and "Light Radius" in f.note.cget("text").replace("Lichtradius", "Light Radius"), f.note.cget("text")
clip[0] = BOOTS.replace("80 to max", "81 to max") + "\n--------\nCorrupted"; f.paste(); assert not f.clean.get() and f.item().corrupted
# Empfehlung aus einem Guide, so wie die Texterkennung sie liest
UNIQUE = "sman version\nHigh investi\nARVIL'S WHEEL\nHARDWOOD TARGE\nTARCE: ITEM LEVEL 100\nQUALITY: +20%\nBLOCK CHANCE: 25%\nARMOUR: 24\nng\n+60 TO MAXIMUM LIFE\nLOSE 196 OF MAXIMUM MANA ON KILL\nUSE AT LEVEL O\nSTAT PRIORITY\nREQUIRED:\n1. # TO LEVEL OF ALL MELEE SKILLS\n2. #% INCREASED PHYSICAL DAMAGE (LOCAL)"
clip[0] = UNIQUE; assert f.paste() == "break" and f.target.name == "Arvil's Wheel" and not f.item().mods and "Melee" not in f.note.cget("text"), f.note.cget("text")
MODS = "#% INCREASED PHYSICAL DAMAGE (LOCAL)\n+5 TO LEVEL OF ALL MELEE SKILLS\nADDS 20 TO 35 PHYSICAL DAMAGE"
en = lambda: [D.mods[i][2][0][0] for i in f.picks]
clip[0] = "Rare Quarterstaff\nQUARTERSTAFF: ITEM LEVEL 82\n" + MODS + "\nSTAT PRIORIN\nREQUIRED:\n1. #% INCREASED ATTACK SPEED"; f.paste()
assert f.target.category == "weapon.warstaff" and sorted(en()) == ["#% increased Physical Damage", "+# to Level of all Melee Skills", "Adds # to # Physical Damage"], (f.target, en())      # die Prioritätenliste zählt nicht
limits = lambda: {D.mods[i][2][0][0]: p.parts[0].limit for i, p in f.picks.items()}
assert list(limits().values()) == [None, 5, 24.75] and not any(p.auto for p in f.picks.values()), limits()        # ohne Zahl kein Wert, Skill-Level ohne Abschlag
# Schwert von einem Guide-Bild: Rune und Modifier mit gleichem Text, „28%“ als „2896“ gelesen
clip[0] = "GALE BEAK\nGREATSWORD\nTWO HAND SWORD: ITEM LEVEL 77\nQUALITY: +20%\nPHYSICAL DAMAGE: 591-1238 (1170.9 DPS)\nRANGE:\n16\n4096 INCREASED PHYSICAL DAMAGE\nGRANTS SKILL: LEVEL 17 BLOOD POOL\n234% INCREASED PHYSICAL DAMAGE\nADDS 51 TO 86 PHYSICAL DAMAGE\n*174 TO ACCURACY RATING\n2896 INCREASED ATTACK SPEED\n[PRESS ALT TO INSPECTI"; f.paste()
assert f.target.category == "weapon.twosword" and limits() == {"#% increased Physical Damage": 210, "Adds # to # Physical Damage": 61.65, "+# to Accuracy Rating": 156, "#% increased Attack Speed": 25}, (f.target.category, limits())
assert {k: e.get() for k, e in f.props.items()} == {"dps": "", "pdps": "", "edps": ""}                # ausfüllbar, aber leer: DPS ergeben sich aus den Modifiern
sword = clip[0].replace("2896", "28%").splitlines(); bad = [x.replace("234% ", "").replace("51 TO 86", "51 TO 88").replace("1170.9", "1179.9") for x in sword]
f.take_guide(bad, sword, sword); assert list(limits().values()) == [210, 61.65, 156, 25], limits()       # eine Lesung verliert oder verwechselt Zahlen
clip[0] = "Item Class: Two Hand Swords\nRarity: Rare\nGale Beak\nGreatsword\n--------\nPhysical Damage: 500-1000\nAttacks per Second: 1.28\n--------\nItem Level: 77\n--------\n150% increased Physical Damage\nAdds 51 to 86 Physical Damage\n20% increased Attack Speed"; f.paste()
assert limits() == {"#% increased Physical Damage": 135, "Adds # to # Physical Damage": 61.65, "#% increased Attack Speed": 18}, limits()           # kopierte Waffe ebenso
assert not any(e.get() for e in f.props.values())
f.props["pdps"].insert(0, "500"); f.props["edps"].insert(0, "20"); f.picks.popitem(); assert {m.prop: m.manual for m in f.item().mods if m.prop} == {"pdps": 500, "edps": 20}       # von Hand
f.take_guide(sword)
heads = sorted((int(w.grid_info()["row"]), w.cget("text")) for w in f.rows.winfo_children() if w.winfo_class() == "Label" and w.cget("text") in [i18n.t(f.SIDE[k]) for k in (0, 1)])
assert [x for _, x in heads] == [i18n.t("Präfixe"), i18n.t("Suffixe")] and all((int(f.inputs[i][0].grid_info()["row"]) > heads[1][0]) == (D.mods[i][0] == 1) for i in f.picks), heads
assert sorted(w.get() for i in f.picks for w in f.inputs[i] if w.winfo_class() == "Entry") == ["156", "210", "25", "61.65"] or "61,65" in str([w.get() for i in f.picks for w in f.inputs[i] if w.winfo_class() == "Entry"])
f.clear(); clip[0] = MODS; f.paste(); assert not f.target and f.note.cget("text"); f.kind.current(n("Spears")); f._kind_changed(); f.paste(); assert f.target.category == "weapon.spear" and len(f.picks) == 3
clip[0] = "Stiefel\n• 30% erhöhte Bewegungsgeschwindigkeit\n• +100 zu maximalem Leben\n• +40% zu Feuerwiderstand"; f.paste(); assert f.target.category == "armour.boots" and sorted(limits().values()) == [27, 36, 90], limits()
clip[0] = "Boots\nARMOUR: 200\nENERGY SHIELD:\n50\n30% increased Movement Speed"; f.paste(); assert {k: e.get() for k, e in f.props.items()} == {"ar": "180", "ev": "", "es": "45"}
clip[0] = "Unsinn"; f.paste(True); assert f.note.cget("text") and f.target
clip[0] = "Item Class: Rings\nRarity: Unique\nVentor's Gamble\nGold Ring\n--------\nItem Level: 80\n--------\n+70 to maximum Life\n-10% to Fire Resistance\n+35% to Cold Resistance\n+20% to Lightning Resistance\n30% increased Rarity of Items found"; f.paste()
assert f.target.name == "Ventor's Gamble" and len(f.picks) == 6 and 63 in [m.manual for m in f.item().mods], [(m.text, m.manual) for m in f.item().mods]
was, seen, D2 = a.check_text, [], f.data.from_item; a.check_text = lambda *x: seen.append(x); f.data.from_item = lambda *x: None
clip[0] = BOOTS; f.paste(); assert seen == [(BOOTS, None)]; a.check_text, f.data.from_item = was, D2              # Unbekanntes geht an die normale Preisprüfung
a.root.destroy(); bad = []
from corpus_check import text as corpus_text
from german_check import to_german
n_ok = lost = 0; P0 = Parser(trade.reference("stats"), trade.reference("items"))
for r in json.loads((R / "tests/corpus.json").read_text("utf8")):
    for s in (corpus_text(r["item"]), to_german(corpus_text(r["item"]))[0]):
        it = P0.parse(s); got = D.from_item(it, C.plan(C.__new__(C), it)[0][0][0], .1)
        if not got: bad.append(it.base); continue
        t, picks, props, left, _ = got; n_ok += 1; lost += len(left); C.build_query(None, *(lambda x: (x, x.mods))(finder.build(t, picks.values(), {k: v for k, v in props.items() if k != "gem"})), 1, 0, {})
print("eingefügt", n_ok, "unbekannt", bad[:8], len(bad), "nicht angehakt", lost); assert n_ok > 200 and len(bad) < 10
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
# Ergebnis und Auswahl stehen im selben Bereich, Strg+E nutzt weiter das Preisfenster
f = a.finder; assert f.result.visible and not a.overlay.visible; f.result.hide(); assert not f.result.visible and f.win.winfo_ismapped()
real = a.parser.parse("Item Class: Boots\nRarity: Rare\nTest\nRough Greaves\n--------\n+50 to maximum Life"); a.item = real; assert a.view is a.overlay; a.item = it; assert a.view is f.result
f._show(boots); q = pick(boots, "movement speed", 0, 2); k = D.mods.index(q.row); f.picks = {k: q}; f._fill(); f.search(); a.root.update(); m = f.app.item.mods[0]; W = f.win
assert f.result.win.winfo_ismapped() and f.box.winfo_ismapped() and f.result.win.winfo_rooty() >= f.box.winfo_rooty() + f.box.winfo_height() and W.winfo_reqheight() <= 940        # Ergebnis unter der Auswahl
def below(): a.root.update(); return (go := next(c for x in W.winfo_children() for c in x.winfo_children() if c.winfo_class() == "Button" and c.cget("text") == i18n.t("Preise suchen"))).winfo_rooty() - f.box.winfo_rooty() - f.box.winfo_height()
assert 0 <= below() < 30; f.result.hide(); assert 0 <= below() < 30; f.search(); a.root.update(); m = a.item.mods[0]         # Knopf direkt unter den Modifiern, mit und ohne Ergebnis
f.toggle(True); a.root.update(); assert not f.result.win.winfo_ismapped() and f.result.visible; f._escape(); a.root.update(); assert f.result.win.winfo_ismapped() and f.result.title.cget("text") == a.item.title
f.result._lower(m, 10); assert f.picks[k].parts[0].limit == 10 and [w.get() for w in f.inputs[k] if w.winfo_class() == "Entry"] == ["10"]
b = next(w for w in f.inputs[k] if w.winfo_class() == "Entry"); b.insert("end", "5"); f._value_typed(f.picks[k], f.picks[k].parts[0], b, None); assert f.result.title.cget("text") != a.item.title
f.picks[k].set_tier(1); f._fill(); combo = next(w for w in f.inputs[k] if w.winfo_class() == "TCombobox"); assert combo.get().startswith("T2: ") and len(combo["values"]) == len(f.picks[k].row[3]) + 1
b = next(w for w in f.inputs[k] if w.winfo_class() == "Entry"); b.delete(0, "end"); b.insert(0, "12"); f._value_typed(f.picks[k], f.picks[k].parts[0], b, None); assert f.picks[k].tier is None and combo.current() == 0       # eigener Wert löst die Stufe ab
f.result._leave_out(m); assert not f.picks and f.result.title.cget("text") == a.item.title; f._escape(); a.root.update(); assert not f.result.visible and not f.result.win.winfo_ismapped()
f._show(D.by_class(next(i for i, c in enumerate(D.classes) if c[0] == "Two Hand Swords"))); f.picks = {vamp: D.pick(vamp)}; f._fill(); assert sum(w.winfo_class() == "Checkbutton" for w in f.inputs[vamp]) == 1
# Strg+V loslassen nach dem Einfügen ändert nichts: keine feste Basis, Ausweichen bleibt
up = type("E", (), {"keysym": "v"}); clip[0] = HELM; f.paste(); f._typed(up); f._typed(type("E", (), {"keysym": "Control_L"})); assert not f.hits and not f.list.winfo_ismapped()
got = {m.prop: m.value for m in f.item().mods if m.prop}; assert f.target.base == "" and got["ev"] == 176.04, got
f.name.insert("end", "x"); f._typed(up); f.name.delete(0, "end"); f.name.insert(0, "Brigand Mask"); f._typed(up); assert f.hits; f._take(); assert f.target.base == "Brigand Mask"           # selbst getippt: weiter mit Basis
assert f.win.winfo_children().index(f.hint) < f.win.winfo_children().index(f.list) and f.hint.winfo_ismapped()           # Trefferliste liegt über dem Hinweis
a.root.destroy(); print("Item-Suche-Prüfung bestanden")
