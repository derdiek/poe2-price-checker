"""Item-Suche ohne Oberfläche: Namen finden, gültige Modifier je Itemart und daraus ein Item für die Preissuche bauen.
mods.json und names.json baut tools/build_mods.py, das Format steht dort."""
import difflib
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from . import i18n
from .item import EXPLICIT_GROUPS, PROP_LABEL, RESIST, Item, Mod, _key

HERE = Path(__file__).resolve().parent
DES = "entweiht"
WEAPON_STATS = ("dps", "pdps", "edps")
LIFE, SPEED, RARITY = "+# to maximum Life", "#% increased Attack Speed", "#% increased Rarity of Items found"
RES = tuple(f"+#% to {x} Resistance" for x in ("Fire", "Cold", "Lightning", "Chaos"))
LEVEL = {x: f"+# to Level of all {x} Skills" for x in ("Spell", "Projectile", "Melee", "Minion", "Trap")}
ATTACK = ("#% increased Physical Damage", "+#% to Critical Damage Bonus", "#% increased Critical Hit Chance", *LEVEL.values())
# Beliebte Modifier je Itemart: (vorab angehakt, weitere weit oben in der Liste). Eine Einschätzung, keine Statistik:
# wenige Schlüsselwerte entscheiden über den Preis, und mehr als zwei Pflichttreffer finden oft nichts.
POPULAR = {
    "accessory.ring": ((LIFE, "+#% to all Elemental Resistances"), (RARITY, *RES, "#% increased Cast Speed", "+# to maximum Mana")),
    "accessory.amulet": ((LIFE, "+# to Spirit"), (LEVEL["Spell"], LEVEL["Projectile"], LEVEL["Melee"], LEVEL["Minion"], "#% increased Critical Damage Bonus", RARITY, "+#% to all Elemental Resistances")),
    "accessory.belt": ((LIFE, RES[0]), (*RES[1:], "+# to Strength", "#% increased Flask Charges gained")),
    "armour.gloves": ((LIFE, SPEED), (LEVEL["Melee"], "#% increased Critical Hit Chance", RARITY, *RES)),
    "armour.boots": ((LIFE, "#% increased Movement Speed"), RES),
    "armour.helmet": ((LIFE, RES[2]), (RARITY, LEVEL["Minion"], "#% increased Critical Hit Chance", "+# to maximum Energy Shield", *RES)),
    "armour.chest": ((LIFE, "+# to Spirit"), ("+# to maximum Energy Shield", *RES)),
    **{f"armour.{x}": ((LIFE, RES[2]), ("#% increased Block chance", "+#% to all Maximum Elemental Resistances", *RES)) for x in ("towershield", "crestshield", "targe", "buckler")},
    "armour.focus": ((LEVEL["Spell"], "+# to maximum Energy Shield"), ("#% increased Cast Speed", "#% increased Critical Hit Chance for Spells", *RES)),
    "armour.quiver": ((LEVEL["Projectile"], SPEED), ("#% increased Damage with Bow Skills", "#% increased Critical Damage Bonus for Attack Damage", "#% increased Critical Hit Chance for Attacks")),
    "weapon.wand": ((LEVEL["Spell"], "#% increased Cast Speed"), ("#% more Spell Damage", "#% increased Critical Hit Chance for Spells", "#% increased Critical Spell Damage Bonus")),
    "weapon.sceptre": ((LEVEL["Minion"], "#% increased Spirit"), ("Minions have #% increased maximum Life", "Allies in your Presence deal #% increased Damage", "+# to maximum Mana")),
    "jewel": ((), ("#% increased Critical Damage Bonus", "#% increased Critical Hit Chance", "#% increased maximum Energy Shield", SPEED, "#% increased Cast Speed")),
    "map.tablet": (("#% increased Pack Size in Map", ), ("#% increased Rarity of Items found in Map", "#% increased Quantity of Waystones found in Map", "Map has #% increased number of Rare Monsters", "Map has #% increased Magic Monsters")),
    "flask.charm": ((), ("#% increased Charges gained", "#% reduced Charges per use", "Gains # Charges per Second")),
    "flask.life": ((), ("#% increased Amount Recovered", "Gains # Charges per Second", "#% increased Charges gained")),
}
POPULAR["weapon.staff"], POPULAR["flask.mana"] = POPULAR["weapon.wand"], POPULAR["flask.life"]


SINGLE = {"Quarterstaves": "quarterstaff", "Staves": "staff", "Foci": "focus"}


def guide_line(s):
    """„2. #% INCREASED PHYSICAL DAMAGE (LOCAL)“ -> Vergleichstext"""
    s = re.sub(r"^\s*(?:\d{1,2}[.)]\s+|[•·*>-]\s+)", "", s.strip())
    return plain(_key(re.sub(r"\s*\((?:local|lokal|implicit|rune|desecrated|crafted|fractured)\)", "", s, flags=re.I)).lstrip("+"))


def same_words(a, b):
    """Lesefehler verändern einzelne Buchstaben. Ein ganz anderes Wort (Attack/Trap) ist ein anderer Modifier."""
    a, b = a.split(), b.split()
    return len(a) != len(b) or all(x == y or len(x) < 4 and len(y) < 4 or difflib.SequenceMatcher(None, x, y).ratio() > .6 for x, y in zip(a, b))


def guide_value(line, text):
    """Zahl zu einem im Guide erkannten Modifier, bei „51 bis 86“ die Mitte wie auf der Trade-Seite. None ohne Zahl."""
    want = text.count("#")
    line = re.sub(r"^\s*\d{1,2}[.)]\s+", "", line)
    if "#%" in text and "%" not in line:            # die Texterkennung liest „28%“ manchmal als „2896“
        line = re.sub(r"(\d)96(?=\s)", r"\1%", line, count=1)
    found = [float(x.replace(",", ".")) for x in re.findall(r"(?<![\d.,])-?\d+(?:[.,]\d+)?", line)]
    fixed = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)]            # „alle 4 Sekunden“ gehört zum Text
    for x in fixed:
        if x in found:
            found.remove(x)
    return sum(found) / want if want and len(found) == want else None


GUIDE_PROPS = {"armour": "ar", "rüstung": "ar", "evasion rating": "ev", "evasion": "ev", "ausweichwert": "ev", "energy shield": "es", "energieschild": "es"}


def guide_props(target, lines):
    """Abwehrwerte im Kopf des Items -> {"ar": Zahl}. DPS fehlen, weil sie sich schon aus den Modifiern ergeben."""
    names = {plain(x): p for x, p in GUIDE_PROPS.items() if p in target.props}
    out = {}
    for n, line in enumerate(lines):
        name, sep, rest = line.partition(":")
        if sep and (hit := difflib.get_close_matches(plain(name.strip()), names, 1, .88)):
            found = re.search(r"\d+", rest) or re.search(r"^\s*\d+", "".join(lines[n + 1:n + 2]))          # die Zahl steht manchmal allein in der nächsten Zeile
            if found:
                out.setdefault(names[hit[0]], float(found[0]))
    return out


def popular(category):
    """Waffen für Angriffe: Der Schaden steckt schon in der DPS, dazu zählt vor allem das Tempo."""
    return POPULAR.get(category) or (((SPEED,), ATTACK) if category.startswith("weapon.") else ((), ()))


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
    lower: bool                     # „reduced“: die Trade-Seite führt den Wert negativ, niedriger ist stärker
    span: tuple | None              # kleinster und größter möglicher Wert, None ohne Zahl
    limit: float | None = None      # gesuchter Grenzwert, None = egal
    must: bool = False
    off: bool = False               # im Ergebnis abgewählt
    twin: bool = False              # Zeile ohne Zahl, die es nur zusammen mit einer anderen des Modifiers gibt: kein eigener Suchwert

    @property
    def shown_span(self):
        """Möglicher Bereich, wie er im Modifier steht: „15 – 35 % reduced“"""
        return self.span and (tuple(sorted(map(abs, self.span))) if self.lower else self.span)

    @property
    def least(self):
        """Mindestwert, wie er im Feld „ab“ steht"""
        return abs(self.limit) if self.lower and self.limit is not None else self.limit

    @least.setter
    def least(self, v):
        self.limit, self.off = -abs(v) if self.lower and v is not None else v, False

    def narrow(self):
        """Der ganze Bereich als Grenze schränkt nichts ein."""
        if self.span and self.limit is not None and self.least <= self.shown_span[0]:
            self.limit = None

    @property
    def label(self):
        return own(self.text, self.shown)


@dataclass
class Pick:
    row: list
    parts: list = field(default_factory=list)
    tier: int | None = None
    auto: bool = False              # vom Tool vorab angehakt und noch unberührt
    sure: bool = False              # hat jedes Exemplar dieses Uniques: ohne Grenze unnötig in der Suche

    def set_tier(self, n):
        self.tier = n
        for i, p in enumerate(self.parts):
            if p.span:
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
    extra: list = field(default_factory=list)       # [Nummer, im Guide eindeutig]: Essenz- und Legierungs-Modifier, nur wenn das Item sie nennt
    sums: dict = field(default_factory=dict)        # Suchwert -> höchste Summe aus mehreren Modifiern


class Data:
    def __init__(self):
        d, n = _load("mods.json"), _load("names.json")
        self.classes, self.mods, self.uniques = d["classes"], d["mods"], d["uniques"]
        self.vary = d["vary"]
        self.extra = d["extra"]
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
        armour = cat.startswith("armour") and cat != "armour.quiver"
        weapon = cat.startswith("weapon") and not cat.endswith(("wand", ".staff", "sceptre", "trap"))
        props = WEAPON_STATS if weapon else tuple(p for p in ("ar", "ev", "es") if not v[3] or p in v[3]) if armour else ()
        base = name[0] if name else v[2]
        title = own(name[0], name[1]) if name else own(cls, de) + (f" ({own(v[0], v[1])})" if v[0] else "")
        # Art der Abwehr ohne Basis: nur Items, die jeden dieser Werte wirklich haben
        return Target(title, "normal", base, category=cat, mods=v[4], props=props, sums=v[5], extra=self.extra[c])

    def needs(self, c, v):
        """Abwehrwerte, die eine Unterart wie „Rüstung und Energieschild“ ausmachen."""
        return tuple(self.classes[c][4][v][3])

    def pick(self, i):
        row = self.mods[i]
        p = Pick(row)
        for k, (en, de, ids, lower) in enumerate(row[2]):
            flat = [x for t in row[3] for x in t[k + 1] if x is not None]
            p.parts.append(Part(en, de, ids, lower, (min(flat), max(flat)) if flat else None))
        lead = next((x for x in p.parts if x.span), p.parts[0])
        for x in p.parts:
            x.twin = x is not lead and not x.span
        return p

    @staticmethod
    def possible(target, p):
        """Möglicher Bereich im Feld „Möglich“. Die Trade-Seite zählt gleiche Werte zusammen, also zählt auch hier die höchste Summe."""
        low, high = p.shown_span
        return low, high if p.lower else max(high, target.sums.get(p.ids[0], high))

    def title(self, i):
        return "\n".join(own(s[0], s[1]) for s in self.mods[i][2])

    def popular(self, target):
        """-> ([vorab anzuhakende Nummern], [weitere beliebte])"""
        rows = {}
        for i in target.mods:
            side, des, parts = self.mods[i][:3]
            if side < 2 and not des and len(parts) == 1 and target.category:
                rows[parts[0][0]] = i                   # Seltenheit gibt es als Präfix und Suffix: das Suffix steht später und gilt
        return tuple([rows[x] for x in names if x in rows] for names in popular(target.category))

    def from_item(self, it, use, discount):
        """Kopiertes Item in die Auswahl übernehmen. use: Modifier, die auch die Preisprüfung nehmen würde.
        -> (Target, {Nummer: Pick}, {Wert: Mindestwert}, [nicht Übernommenes]) oder None"""
        unique = it.rarity == "Unique"
        name = next((n for n in self.names_of(it.name if unique else it.base) if (self.sorts[n[2]][0] == "unique") == unique), None)
        if not name:
            return None
        gear = len(name) > 5
        target = self.by_name(name) if not gear or it.rarity == "Normal" else self.by_class(name[5], name[6])
        picks, left, done = {}, [], set()
        mods = [m for m in it.mods if m.ids and (m.kind in EXPLICIT_GROUPS or m.kind == "enchant" and it.corrupted)]
        wanted = [m for m in mods if (m in use or m.note == "in DPS enthalten" or not m.enabled and RESIST.match(_key(m.text))) and not m.minor]        # Widerstände zählen sonst nur in ihrer Summe
        of = lambda ids: next((m for m in mods if set(ids) & set(m.ids)), None)
        for m in wanted:
            if id(m) in done:
                continue
            rows = [i for i in target.mods if any(set(m.ids) & set(s[2]) for s in self.mods[i][2]) and all(of(s[2]) for s in self.mods[i][2])]
            if not rows:
                rows = [i for i, _ in target.extra if any(set(m.ids) & set(s[2]) for s in self.mods[i][2]) and all(of(s[2]) for s in self.mods[i][2])]
            if not rows:
                left.append(m)
                continue
            i = min(rows, key=lambda i: (len(self.mods[i][2]), self.mods[i][1] != (m.kind == "desecrated")))
            if i not in target.mods:
                target.mods = target.mods + [i]
            pick = picks[i] = self.pick(i)
            pick.sure = i in target.sure
            for p in pick.parts:
                own_mod = of(p.ids)
                done.add(id(own_mod))
                if own_mod not in wanted:
                    p.off = True
                    continue
                p.must = own_mod.key and not pick.sure
                if p.span:
                    p.limit = own_mod.bound(discount)
                    p.narrow()
        left += [m for m in mods if m.minor and m not in wanted]
        props = {m.prop: m.bound(discount) for m in use if m.kind == "prop" and m.prop in target.props and m.prop not in WEAPON_STATS and m.value}         # DPS ergeben sich aus den übernommenen Modifiern
        if target.gem and it.gem_level:
            props["gem"] = it.gem_level
        return target, picks, props, [(m.shown if i18n.lang == "de" else "") or m.text for m in left], name

    def guide_target(self, lines):
        """Worum es in einem Guide geht: Unique, Basis oder Itemart -> (Namenseintrag oder None, Nummer der Itemart oder None)"""
        found = {}
        for n, keys, _ in self.names:
            if self.sorts[n[2]][0] == "unique" or len(n) > 5:
                for k in keys:
                    found.setdefault(k, n)
        unique = [k for k, n in found.items() if self.sorts[n[2]][0] == "unique"]
        rest = [k for k, n in found.items() if len(n) > 5]
        texts = [plain(s.strip()) for s in lines if len(s.strip()) > 4]
        for keys in (unique, rest):
            for exact in (True, False):
                for s in texts:
                    hit = (s in keys and [s]) if exact else difflib.get_close_matches(s, keys, 1, .88)
                    if hit:
                        return found[hit[0]], None
        kinds = {}
        for i, c in enumerate(self.classes):
            for k in (c[0], c[1], SINGLE.get(c[0], c[0].removesuffix("s"))):
                kinds[plain(k)] = i
        for s in lines:
            hit = difflib.get_close_matches(plain(s.split(":")[0].strip()), kinds, 1, .8)
            if hit:
                return None, kinds[hit[0]]
        return None, None

    def guide(self, target, readings):
        """Mehrere Lesungen desselben Bilds (oder ein Text) abgleichen: Je Zahl gilt, was am häufigsten gelesen wurde.
        -> ({Nummer: Wert oder None}, [nicht möglich], {Wert im Kopf: Zahl})"""
        mods = [self.guide_mods(target, lines) for lines in readings]
        props = [guide_props(target, lines) for lines in readings]

        def most(found):
            found = [v for v in found if v is not None]
            return max(found, key=found.count) if found else None                          # bei Gleichstand die erste Lesung
        ids = [i for i in dict.fromkeys(i for m, _ in mods for i in m) if i in mods[0][0] or sum(i in m for m, _ in mods) > 1]
        keys = dict.fromkeys(k for p in props for k in p)
        return {i: most([m.get(i) for m, _ in mods]) for i in ids}, mods[0][1], {k: most([p.get(k) for p in props]) for k in keys}

    def guide_mods(self, target, lines):
        """Modifier, die im Guide auf dem Item stehen -> ({Nummer: Wert oder None}, [auf diesem Item nicht möglich])"""
        end = next((i for i, s in enumerate(lines) if difflib.SequenceMatcher(None, plain(s.strip()), "stat priority").ratio() > .8), None)
        lines = lines[:end]                                 # die Prioritätenliste darunter gilt nicht für dieses Item
        mine, every = {}, {}
        for i, (side, des, parts, _) in enumerate(self.mods):
            if len(parts) == 1 and side != 2:
                for s in parts[0][:2]:
                    if s:
                        every.setdefault(guide_line(s), s)
        for i in target.mods:
            side, des, parts = self.mods[i][:3]
            if len(parts) == 1 and side != 2:
                for s in parts[0][:2]:
                    if s and (not des or guide_line(s) not in mine):
                        mine[guide_line(s)] = i
        for i in target.mods + [i for i, clear in target.extra if clear]:                   # aus Essenzen und Legierungen, dazu Modifier aus mehreren Zeilen ohne Zahl
            side, des, parts, tiers = self.mods[i]
            if side < 2 and (len(parts) == 1 and i not in target.mods or len(parts) > 1 and tiers[0][1][0] is None):
                for p in parts:
                    for s in p[:2]:
                        if s:
                            mine.setdefault(guide_line(s), i)
        near = lambda s, keys: next(iter([s] if s in keys else [k for k in difflib.get_close_matches(s, keys, 3, .9) if same_words(s, k)]), None) if len(s) > 6 else None
        picks, left, skip = {}, [], False
        for n, line in enumerate(lines):
            if skip:
                skip = False
                continue
            s, both = guide_line(line), guide_line(line + " " + lines[n + 1]) if n + 1 < len(lines) else ""
            for text in (both, s):                          # lange Modifier stehen auf zwei Zeilen
                if k := near(text, mine):
                    skip = text is both
                    i, v = mine[k], guide_value(line + " " + lines[n + 1] if skip else line, self.mods[mine[k]][2][0][0])
                    old = picks.get(i)              # Rune und Modifier mit gleichem Text: der größere Wert ist der Modifier
                    picks[i] = old if v is None or old is not None and abs(old) >= abs(v) else v
                    break
                if k := near(text, every):
                    skip = text is both
                    left.append(every[k])
                    break
        target.mods = target.mods + [i for i in picks if i not in target.mods]
        return picks, list(dict.fromkeys(left))

    def names_of(self, en):
        return [n for n, _, _ in self.names if n[0] == en]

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
    """Gesuchter Mindestwert als Text"""
    return f"{p.limit if p.span and p.span[0] < 0 < p.span[1] else abs(p.limit):g}"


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
            if p.ids[0] in seen or p.off or p.twin or pick.sure and p.limit is None:                    # gleiche Werte zählt die Trade-Seite zusammen
                continue
            seen.add(p.ids[0])
            one = p.limit is not None and p.text.count("#") == 1
            fill = lambda s: s.replace("#", value(p)) if one else s
            it.mods.append(Mod(fill(p.text), "enchant" if pick.row[0] == 2 else "explicit", p.limit, list(p.ids), lower_better=p.lower,
                               shown=fill(p.shown) if i18n.lang == "de" else "", key=p.must, note=DES if pick.row[1] else "",
                               tier=None if pick.tier is None else pick.tier + 1))
            it.mods[-1].part = pick, p
            if p.limit is not None and pick.row[0] != 3:
                it.mods[-1].steps = weaker(pick.row[3], k, p)
    for m in it.mods:
        m.manual = m.value                          # eingegebene Grenze gilt genau, ohne Abschlag
    it.raw = json.dumps([target.title, target.base, clean, gem_level, [[m.text, m.prop, m.value, m.key, m.ids] for m in it.mods]])
    return it
