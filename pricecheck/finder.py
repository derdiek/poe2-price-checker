"""Item-Suche ohne Oberfläche: Namen finden, gültige Modifier je Itemart und daraus ein Item für die Preissuche bauen.
mods.json und names.json baut tools/build_mods.py, das Format steht dort."""
import json
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from . import i18n
from .item import PROP_LABEL, Item, Mod

HERE = Path(__file__).resolve().parent
DES = "entweiht"
WEAPON_STATS = ("dps", "pdps", "edps")


def _load(name):
    path = HERE / "seed" / name                     # im fertigen Programm, sonst liegt die Datei in tools
    return json.loads((path if path.exists() else HERE.parent / "tools" / name).read_text("utf8"))


def plain(s):
    s = unicodedata.normalize("NFD", s.lower()).replace("’", "'").replace("`", "'")
    return "".join(c for c in s if not "\u0300" <= c <= "\u036f")


def own(en, de):
    return de or en if i18n.lang == "de" else en


@dataclass
class Part:
    """Ein Suchwert eines Modifiers. Manche Modifier haben zwei, z. B. Rüstung und Leben."""
    text: str
    shown: str
    ids: list
    lower: bool                     # niedriger ist besser
    span: tuple | None              # kleinster und größter möglicher Wert, None ohne Zahl
    limit: float | None = None      # gesuchter Grenzwert, None = egal
    other: float | None = None      # Grenze auf der Gegenseite, None = egal
    must: bool = False
    off: bool = False               # im Ergebnis abgewählt

    @property
    def range(self):
        """[von, bis]"""
        return [self.other, self.limit] if self.lower else [self.limit, self.other]

    def set_range(self, k, v):
        """k: 0 = von, 1 = bis"""
        if (k == 1) == self.lower:
            self.limit = v
        else:
            self.other = v

    @property
    def free(self):
        return self.limit is None and self.other is None

    @property
    def label(self):
        return own(self.text, self.shown)


@dataclass
class Pick:
    row: list
    parts: list = field(default_factory=list)
    tier: int | None = None
    sure: bool = False              # hat jedes Exemplar dieses Uniques: ohne Grenze unnötig in der Suche

    def set_tier(self, n):
        self.tier = n
        for i, p in enumerate(self.parts):
            if p.span:
                p.other = None
                p.limit = None if n is None else self.row[3][n][i + 1][1 if p.lower else 0]


@dataclass
class Target:
    """Wonach gesucht wird: eine Itemart, eine Basis, ein Unique oder etwas ohne Modifier (Währung, Gemme)."""
    title: str
    color: str
    base: str = ""
    name: str = ""
    category: str = ""
    mods: list = field(default_factory=list)        # Nummern in Data.mods
    props: tuple = ()
    gem: bool = False
    sure: list = field(default_factory=list)        # davon hat jedes Exemplar


class Data:
    def __init__(self):
        d, n = _load("mods.json"), _load("names.json")
        self.classes, self.mods, self.uniques = d["classes"], d["mods"], d["uniques"]
        self.vary = d["vary"]
        self.sorts = n["sorts"]
        self.names = [(x, (plain(x[0]), plain(x[1])), (x[3] or x[0]).startswith(("Runeforged ", "Runemastered "))) for x in n["names"]]

    def find(self, text, limit=40):
        """Namen zum getippten Text, beste zuerst."""
        text = plain(text.strip())
        words, mine, hits = text.split(), i18n.lang == "de", []
        if len(text) < 2:
            return []
        for n, keys, rune in self.names:
            best = 99
            for i, k in enumerate(keys):
                if all(w in k for w in words):
                    place = 0 if k == text else 2 if k.startswith(text) else 4 if all(f" {w}" in f" {k}" for w in words) else 6
                    best = min(best, place + (i != mine))
            if best < 99:
                hits.append(((best, rune, self.sorts[n[2]][0] != "unique", len(keys[0])), n))
        return [n for _, n in sorted(hits, key=lambda h: h[0])[:limit]]

    def describe(self, n):
        """-> (Name, Art samt Basis, Farbe)"""
        color, en, de = self.sorts[n[2]]
        bits = [i18n.t("Unique") if color == "unique" else "", own(en, de), own(n[3], n[4])]
        return own(n[0], n[1]), " · ".join(filter(None, bits)), color

    def by_name(self, n):
        color, sort, _ = self.sorts[n[2]]
        if len(n) > 5:
            return self.by_class(n[5], n[6], n)
        if color == "unique":
            vary = self.vary.get(n[0], [])
            sure = [i for i in self.uniques.get(n[0], []) if self.mods[i][0] == 3 and i not in vary]
            still = [i for i in sure if self.mods[i][3][0][1][0] == self.mods[i][3][0][1][1]]       # bei jedem Exemplar gleich, also kein Suchwert
            return Target(own(n[0], n[1]), color, n[3], n[0], "unique", [i for i in self.uniques.get(n[0], []) if i not in still],
                          sure=[i for i in sure if i not in still])
        return Target(own(n[0], n[1]), color, n[0], gem=color == "gem" and sort != "Uncut Gem")

    def by_class(self, c, v=0, name=None):
        cls, de, cat, _, variants = self.classes[c]
        v = variants[v]
        weapon = cat.startswith("weapon") and not cat.endswith(("wand", ".staff", "sceptre", "trap"))
        armour = cat.startswith("armour") and cat != "armour.quiver"
        props = WEAPON_STATS if weapon else tuple(p for p in ("ar", "ev", "es") if not v[3] or p in v[3]) if armour else ()
        base = name[0] if name else v[2]
        title = own(name[0], name[1]) if name else own(cls, de) + (f" ({own(v[0], v[1])})" if v[0] else "")
        # Art der Abwehr ohne Basis: nur Items, die jeden dieser Werte wirklich haben
        return Target(title, "normal", base, category=cat, mods=v[4], props=props)

    def needs(self, c, v):
        """Abwehrwerte, die eine Unterart wie „Rüstung und Energieschild“ ausmachen."""
        return tuple(self.classes[c][4][v][3])

    def pick(self, i):
        row = self.mods[i]
        p = Pick(row)
        for k, (en, de, ids, lower) in enumerate(row[2]):
            flat = [x for t in row[3] for x in t[k + 1] if x is not None]
            p.parts.append(Part(en, de, ids, lower, (min(flat), max(flat)) if flat else None))
        return p

    def title(self, i):
        return "\n".join(own(s[0], s[1]) for s in self.mods[i][2])

    def groups(self, target, words=""):
        """-> [(Seite, [Nummern])], Seite: 0 Präfix, 1 Suffix, 2 verderbt, 3 Unique"""
        words = words.lower().split()
        out = {}
        for i in target.mods:
            m = self.mods[i]
            if all(w in " ".join(s[0] + " " + s[1] for s in m[2]).lower() for w in words):
                out.setdefault(m[0], []).append(i)
        key = lambda i: (self.mods[i][1], plain(self.title(i)).lstrip("+-#% "))
        return [(side, sorted(out[side], key=key)) for side in (3, 0, 1, 2) if side in out]


def weaker(tiers, k, p, most=3):
    """Bis zu drei niedrigere Stufen als die gesuchte -> [(Stufe, Grenzwert)], gleichmäßig verteilt."""
    out = []
    for n, r in enumerate(tiers, 1):
        v = r[k + 1][1 if p.lower else 0]
        if (v > p.limit if p.lower else v < p.limit) and v not in [x for _, x in out]:
            out.append((n, v))
    return out if len(out) <= most else [out[round(i * (len(out) - 1) / (most - 1))] for i in range(most)]


def value(p):
    """Gesuchte Grenzen als Text: 25, 20–30 oder ≤30"""
    show = (lambda v: f"{v:g}") if p.span and p.span[0] < 0 < p.span[1] else lambda v: f"{abs(v):g}"
    if p.other is None:
        return show(p.limit)
    if p.limit is None:
        return ("≥" if p.lower else "≤") + show(p.other)
    a, b = sorted((p.limit, p.other), key=float if p.span and p.span[0] < 0 < p.span[1] else abs)
    return show(a) if a == b else f"{show(a)}–{show(b)}"


def build(target, picks, props, clean=True, gem_level=0):
    """Item für die Preissuche. props: {"dps": Mindestwert}"""
    it = Item(rarity="Unique" if target.name else "Rare" if target.category else "Gem" if target.gem else "Currency", name=target.name, base=target.base,
              category=target.category, corrupted=not clean or any(p.row[0] == 2 for p in picks), gem_level=gem_level, built=True)
    it.shown_name = target.title
    for p, v in props.items():
        it.mods.append(Mod(PROP_LABEL[p], "prop", v, prop=p))
    seen = set()
    for pick in picks:
        for k, p in enumerate(pick.parts):
            if p.ids[0] in seen or p.off or pick.sure and p.free:                    # gleiche Werte zählt die Trade-Seite zusammen
                continue
            seen.add(p.ids[0])
            one = not p.free and p.text.count("#") == 1
            fill = lambda s: s.replace("#", value(p)) if one else s
            it.mods.append(Mod(fill(p.text), "enchant" if pick.row[0] == 2 else "explicit", p.limit, list(p.ids), other=p.other, lower_better=p.lower,
                               shown=fill(p.shown) if i18n.lang == "de" else "", key=p.must, note=DES if pick.row[1] else "",
                               tier=None if pick.tier is None else pick.tier + 1))
            it.mods[-1].part = pick, p
            if p.limit is not None and pick.row[0] != 3:
                it.mods[-1].steps = weaker(pick.row[3], k, p)
    for m in it.mods:
        m.manual = m.value                          # eingegebene Grenze gilt genau, ohne Abschlag
    it.raw = json.dumps([target.title, target.base, clean, gem_level, [[m.text, m.prop, m.value, m.other, m.key, m.ids] for m in it.mods]])
    return it
