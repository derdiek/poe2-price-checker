"""Currency Exchange aus einem echten Bildschirmfoto (exchange.json): jedes Item genau einmal, in der richtigen Zelle, mit Kurs in Handelswährung."""
import json
from corpus_check import P, R, trade
from pricecheck import i18n, scan
i18n.set_language("de")
p = trade.Prices("X", trade.reference("static")); ids, G = p.ids, P.german.items
d = json.loads((R / "tests/exchange.json").read_text("utf8"))
def run(raw, scale, g=G):
    L = scan.Lines(); L.raw, L.scale = raw, scale
    return scan.exchange(L, ids, g)
grid = [("Orb of Augmentation", "Greater Orb of Augmentation", "Perfect Orb of Augmentation"), ("Orb of Transmutation", "Greater Orb of Transmutation", "Regal Orb"),
        ("Greater Regal Orb", "Exalted Orb", "Chaos Orb"), ("Vaal Orb", "Orb of Alchemy", "Divine Orb"), ("Orb of Chance", "Artificer's Orb"),
        ("Lesser Jeweller's Orb", "Greater Jeweller's Orb"), ("Transmutation Shard", "Regal Shard", "Artificer's Shard"), ("Chance Shard",),
        ("Armourer's Scrap", "Blacksmith's Whetstone", "Arcanist's Etcher"), ("Glassblower's Bauble", "Gemcutter's Prism"), ("Scroll of Wisdom",)]
bottoms = (143, 206, 269, 332, 395, 503, 611, 674, 782, 845, 953)
want = {n: (610 + 297 * c, b) for row, b in zip(grid, bottoms) for c, n in enumerate(row)}
for s in (1, 0.6, 1.4):                                     # andere Auflösungen
    raw = [{**l, **{k: l[k] * s for k in "xyh"}, "w": [[w[0], *(v * s for v in w[1:])] for w in l["w"]]} for l in d["lines"]]
    for g in (None, G):
        got, pitch, left = run(raw, d["scale"], g)
        assert sorted(n for n, _, _ in got) == sorted(want), (s, set(want) ^ {n for n, _, _ in got})
        for n, x, y in got: assert abs(x - want[n][0] * s) < 6 * s and abs(y - want[n][1] * s) < 5 * s, (s, n, x, y, want[n])
few = [l for l in d["lines"] if l["x"] < 300 or l["t"] in ("Vaal Orb", "Orb of Chance")]
got, *_ = run(few, d["scale"]); assert [(n, abs(x - 610) < 8) for n, x, _ in got] == [("Vaal Orb", True), ("Orb of Chance", True)], got
assert run([l for l in few if l["x"] > 300], d["scale"])[0] == [], "zwei Namen ohne das Fenster sind kein Exchange"
for f in ("remnant_gems", "remnant_hover"):
    r = json.loads((R / f"tests/{f}.json").read_text("utf8")); assert run(r["lines"], r.get("scale", 1.6))[0] == [], f
n = {scan._norm(x): x for x in ids}; near = lambda s: scan._exact(scan._norm(s), n, list(n))
assert near("Greater Jeweler's Orb") == "Greater Jeweller's Orb" and near("Lesser Jeweller's Orb") == "Lesser Jeweller's Orb" and near("Great Jeweller's Orb") is None
p.traded = {ids["Orb of Alchemy"]: ("chaos", 20.0), ids["Divine Orb"]: ("chaos", 1 / 18.26), ids["Chaos Orb"]: ("exalted", 1.0), ids["Exalted Orb"]: ("divine", 331.0), ids["Regal Orb"]: ("unbekannt", 4.0)}; p.data = {"exalted": 1.0, "chaos": 18.0}
assert [p.ratio(x) for x in ("Orb of Alchemy", "Divine Orb", "Chaos Orb", "Exalted Orb", "Regal Orb", "Vaal Orb")] == [
    ("0,9 ex", "20 : 1 chaos", "chaos"), ("329 ex", "18,3 chaos", "chaos"), ("1 ex", "", "exalted"), ("331 : 1 div", "", "divine"), ("4 : 1 unbekannt", "", "unbekannt"), None]
print("Exchange-Prüfung bestanden:", len(want), "Items, drei Auflösungen")

# Bestand: Ecken der Symbole aus einem echten Bild, 12 Items davon ohne Stückzahl
d = json.load(open("tests/exchange_stock.json"))
none = {n for n, c in d["cells"].items() if not scan._digit([list(bytes.fromhex(r)) for r in c], d["pitch"])}
assert none == {"Perfect Orb of Transmutation", "Perfect Regal Orb", "Greater Exalted Orb", "Perfect Exalted Orb", "Greater Chaos Orb",
                "Perfect Chaos Orb", "Orb of Annulment", "Fracturing Orb", "Hinekora's Lock", "Mirror of Kalandra", "Cryptic Key",
                "Perfect Jeweller's Orb"}, none
print("Bestand-Prüfung bestanden:", len(none), "ohne,", len(d["cells"]) - len(none), "mit")

# Ohne Zahl unter "Popular": der zweite Eintrag entscheidet
def L(*t):
    l=scan.Lines([a for a,_ in t]); l.scale=1.0; l.raw=[{'t':a,'x':x,'y':10,'h':20,'w':[[a,x,10,90,20]]} for a,x in t]; return l
hit=[]
class O: bright=lambda s,at,w,h:list(range(len(at)))
scan._digit=lambda c,p:c in hit
sp=[('Divine Orb',600,200),('Vaal Orb',900,200),('Divine Orb',600,600)]; m=lambda *t:scan.missing(O(),sp,297,L(*t),L(*t))
assert m(('I HAVE',500),('RUNES',20))=={'Divine Orb','Vaal Orb'}
assert m(('I HAVE',500),('POPULAR',20))=={'Divine Orb','Vaal Orb'}
assert m(('I HAVE',500),('POPULAR',600))==set()
assert m(('I WANT',500),('RUNES',20))==set()
hit[:]=[2]; assert m(('I HAVE',500),('POPULAR',600))=={'Vaal Orb'}
print("Popular-Prüfung bestanden")
