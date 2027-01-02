"""Liest den Item-Text aus der Zwischenablage und ordnet jeden Modifier der Trade-API zu."""
import re
from dataclasses import dataclass, field

from .german import German, is_german
from .i18n import t as tr

NUM = r"[+-]?\d+(?:\.\d+)?"
ROLL = re.compile(r"(?<=\d)\([+-]?[\d.]+(?:[-–—][+-]?[\d.]+)?\)")          # 94(80-99) -> 94, +38(-40-+40) -> +38
OPEN = re.compile(r"\((?:\.\.\.|…)\)")                    # "Grants Lesser Assault Affinity(...)": zufällig aus vielen gewählt
TAG = re.compile(r" \((rune|added rune|enchant|implicit|desecrated|crafted|fractured|mutated|scourge)\)$")
HEADER = re.compile(r'^\{ (?P<kind>[^"—(]*?)\s*(?:"(?P<name>[^"]*)")?\s*(?:\((?:Tier|Rank): (?P<tier>\d+)\))?\s*(?:—.*)?\}$')
DETAILS = re.compile(r"^\{ ", re.M)          # Kopfzeilen der Modifier, nur bei Strg+Alt+C
EXPLICIT_GROUPS = ("explicit", "fractured", "crafted", "desecrated")

CATEGORY = {
    "Claws": "weapon.claw", "Daggers": "weapon.dagger", "One Hand Swords": "weapon.onesword",
    "One Hand Axes": "weapon.oneaxe", "One Hand Maces": "weapon.onemace", "Spears": "weapon.spear",
    "Flails": "weapon.flail", "Two Hand Swords": "weapon.twosword", "Two Hand Axes": "weapon.twoaxe",
    "Two Hand Maces": "weapon.twomace", "Quarterstaves": "weapon.warstaff", "Talismans": "weapon.talisman",
    "Bows": "weapon.bow", "Crossbows": "weapon.crossbow", "Wands": "weapon.wand", "Sceptres": "weapon.sceptre",
    "Staves": "weapon.staff", "Fishing Rods": "weapon.rod", "Traps": "weapon.trap",
    "Helmets": "armour.helmet", "Body Armours": "armour.chest", "Gloves": "armour.gloves", "Boots": "armour.boots",
    "Quivers": "armour.quiver", "Shields": "armour.shield", "Tower Shields": "armour.towershield",
    "Targes": "armour.targe", "Crest Shields": "armour.crestshield", "Foci": "armour.focus",
    "Bucklers": "armour.buckler", "Amulets": "accessory.amulet", "Belts": "accessory.belt", "Rings": "accessory.ring",
    "Jewels": "jewel", "Life Flasks": "flask.life", "Mana Flasks": "flask.mana", "Charms": "flask.charm",
    "Waystones": "map.waystone", "Tablet": "map.tablet", "Tablets": "map.tablet", "Relics": "sanctum.relic",
}
# Hier entscheidet die Basis über mögliche Modifier, also wird nach der Basis statt der Kategorie gesucht.
SEARCH_BY_BASE = ("jewel", "flask", "map", "sanctum")

DEFENCES = {"Armour": "ar", "Evasion Rating": "ev", "Evasion": "ev", "Energy Shield": "es", "Runic Ward": "ward"}
PROP_LABEL = {"dps": "DPS gesamt", "pdps": "Physische DPS", "edps": "Elementare DPS", "ar": "Rüstung",
              "ev": "Ausweichen", "es": "Energieschild", "ward": "Runic Ward", "spirit": "Spirit", "block": "Blockchance"}
LOCAL_ARMOUR = re.compile(r"armour|evasion|energy shield|block chance|ward", re.I)
LOCAL_DEFENCE_MOD = re.compile(
    r"^(?:# to (?:armour|evasion rating|maximum energy shield|maximum runic ward)"
    r"|#% increased (?:armour|evasion|energy shield|runic ward|block chance)[\w, ]*)$", re.I)
LOCAL_DAMAGE_MOD = re.compile(
    r"^(?:adds # to # (?:physical|fire|cold|lightning|chaos) damage|#% increased (?:physical damage|attack speed))$", re.I)

RESIST = re.compile(r"^#% to (.+?) resistances?$", re.I)
# Kaum preisrelevant: fällt bei zu wenigen Treffern zuerst aus der Suche.
MINOR = re.compile(r"light radius|attribute requirements|stun threshold|life regeneration|mana regeneration|"
                   r"thorns|per enemy killed|accuracy rating|duration of (?:bleeding|poison|ignite)|"
                   r"freeze threshold|ailment threshold|flask charges|stun duration", re.I)

# Entscheidet über den Preis: muss jedes Vergleichsangebot haben.
LEVELS = re.compile(r"^\+?[\d.]+ to level of all .*skill", re.I)
KEY = re.compile(LEVELS.pattern + r"|^[\d.]+% increased movement speed$|^\+?[\d.]+ to spirit$|^(?!.*(?:forking|minions)).*\bfire\b.* additional (?:arrow|projectile)", re.I)


class ParseError(Exception):
    pass


@dataclass
class Mod:
    text: str
    kind: str                       # explicit, implicit, rune, enchant, ... oder prop / pseudo
    value: float | None = None
    ids: list = field(default_factory=list)
    tier: int | None = None
    enabled: bool = True
    lower_better: bool = False      # "20% reduced ...": API-Wert ist negativ, kleiner ist besser
    minor: bool = False
    note: str = ""
    prop: str = ""
    shown: str = ""                 # Originaltext bei deutschem Spiel
    fixed: bool = False             # ohne Wertebereich, also bei jedem Exemplar gleich
    dropped: bool = False           # Haken vom Tool entfernt, weil die Suche ohne diesen Wert lief
    other: float | None = None      # zweite Grenze aus der Item-Suche, gegenüber von manual
    part: tuple | None = None       # Item-Suche: woher in der Auswahl der Wert stammt
    key: bool = False               # Pflichtwert, darf in keiner Suchstufe fehlen
    roll: float | None = None       # Lage im Wertebereich: 0 = schlechtester, 1 = bester Wurf

    def bound(self, discount):
        """Suchgrenze nach Abschlag (discount 0.1 = 10 %)."""
        if self.value is None:
            return None
        if self.key and LEVELS.match(self.text):
            return self.value       # ein Skill-Level weniger ist eine andere Preisklasse
        v = self.value * (1 - discount) if self.lower_better else self.value - abs(self.value) * discount
        if abs(self.value) >= 10 and float(self.value).is_integer():
            return int(v)           # int() rundet Richtung 0, bei lower_better also zur weiteren Grenze
        return round(v, 2)


@dataclass
class Item:
    cls: str = ""
    rarity: str = ""
    name: str = ""
    base: str = ""
    category: str = ""
    ilvl: int = 0
    quality: int = 0
    corrupted: bool = False
    mirrored: bool = False
    unidentified: bool = False
    gem_level: int = 0
    gem_sockets: int = 0
    mods: list = field(default_factory=list)
    unknown: list = field(default_factory=list)
    raw: str = ""
    shown_name: str = ""            # Originalnamen bei deutschem Spiel
    shown_base: str = ""
    built: bool = False             # in der Item-Suche zusammengestellt, kein echtes Exemplar
    plain: bool = False             # von Hand nur mit Strg+C kopiert, ohne Stufen und Wertebereiche

    @property
    def title(self):
        return self.shown_name or self.name or self.base

    @property
    def base_title(self):
        return self.shown_base or self.base


def _key(text):
    text = re.sub(r"\+(?=[#\d])", "", text)
    return re.sub(r"(?<!\S)-#", "#", re.sub(r"\s+", " ", re.sub(NUM, "#", text))).strip().lower()      # die API schreibt auch "-# seconds"


def _canon(text):
    """Einheitliche Schreibweise für Stat-Texte: Kleinbuchstaben, Einzahl, "an additional" als Zahl."""
    text = re.sub(r"\s+", " ", re.sub(r"\+(?=[#\d])", "", text)).strip().lower()
    text = re.sub(r"\ban additional\b", "1 additional", text)
    text = re.sub(r"(?<=[a-z]{2})(?:(?<=x|h)es|(?<!s)s)\b", "", text)
    return text


class StatIndex:
    """Alle Stats der Trade-API, nachschlagbar über den Text ohne Zahlen."""
    SUFFIX = re.compile(r" \((Local|Global|Charm|Gold Piles|Jewel|Flask|Jewellery|Armour|Weapons|Tablets)\)$")

    def __init__(self, data):
        self.by_key = {}
        for group in data["result"]:
            if group["id"] == "pseudo":
                continue
            for e in group["entries"]:
                text = e["text"]
                m = self.SUFFIX.search(text)
                suffix = m[1] if m else ""
                if m:
                    text = text[:m.start()]
                canon = _canon(text)
                strict = self._regex(canon)
                # "contains 1 additional Chest" steht in der API auch für 2, 3, ...
                loose = self._regex(re.sub(r"(?<![\d.#])1(?![\d.%])", "#", canon))
                self.by_key.setdefault(_key(canon), []).append((group["id"], e["id"], strict, loose, suffix))

    @staticmethod
    def _regex(canon):
        return re.compile(re.escape(canon).replace(r"\#", f"({NUM})") + "$")

    def _exact(self, text):
        text = _canon(text)
        entries = self.by_key.get(_key(text), ())
        for which in (2, 3):
            hits = [(e[0], e[1], e[4], [float(g) for g in m.groups()])
                    for e in entries if (m := e[which].match(text))]
            if hits:
                return hits
        return []

    def match(self, text):
        """-> (hits, invertiert)"""
        if hits := self._exact(text):
            return hits, False
        for a, b in (("reduced", "increased"), ("increased", "reduced"), ("less", "more"), ("more", "less"), ("slower", "faster"), ("faster", "slower")):
            if re.search(rf"\b{a}\b", text):
                if hits := self._exact(re.sub(rf"\b{a}\b", b, text, count=1)):
                    return hits, True
        if m := re.match(r"^(\d+)% chance to (\w+) on hit$", text, re.I):      # API: "Dazes on Hit" mit Wert
            if hits := self._exact(f"{m[2]}s on Hit"):
                return [(g, i, l, [float(m[1])]) for g, i, l, _ in hits], False
        return [], False


class Parser:
    def __init__(self, stats, items):
        self.german, self.shown = German(), {}
        self.stats = StatIndex(stats)
        self.bases = {}
        self.gems = {e["type"] for g in items["result"] if g["id"] == "gem" for e in g["entries"]}
        for group in items["result"]:
            for e in group["entries"]:
                self.bases.setdefault(e["type"], group["id"])
        self.bases_long = sorted(self.bases, key=len, reverse=True)

    # ---------- Kopf und Eigenschaften ----------
    def parse(self, text):
        raw = text = text.replace("\r\n", "\n").strip()
        self.shown, names_de = {}, ("", "")
        if is_german(text):
            text, self.shown, *names_de = self.german.translate(text)
        if not text.startswith("Item Class:"):
            raise ParseError(tr("Kein PoE2-Item erkannt. Das Spiel muss auf Deutsch oder Englisch laufen."))
        it = Item(raw=raw, shown_name=names_de[0], shown_base=names_de[1])
        sections = [[l.rstrip() for l in s.strip("\n").split("\n")] for s in re.split(r"\n-{8}(?=\n|$)", text)]
        head = [l for l in sections[0] if l]
        it.cls = head[0].split(":", 1)[1].strip()
        names = []
        for line in head[1:]:
            if line.startswith("Rarity:"):
                it.rarity = line.split(":", 1)[1].strip()
            elif not line.startswith("You cannot use"):
                names.append(line)
        if not names:
            raise ParseError(tr("Item-Name fehlt im kopierten Text."))
        it.category = CATEGORY.get(it.cls, "")
        rest = sections[1:]
        flat = [l for s in rest for l in s]
        it.unidentified = "Unidentified" in flat
        it.corrupted = any(l in ("Corrupted", "Twice Corrupted") for l in flat)
        it.mirrored = "Mirrored" in flat
        self._names(it, names)

        props = {}
        for line in flat:
            m = re.match(r"^([A-Z][A-Za-z ]+): (.+)$", line)
            if m and m.group(1) not in props:
                props[m.group(1)] = m.group(2)
        it.ilvl = self._num(props.get("Item Level"))
        it.quality = self._num(props.get("Quality"))
        if "Gem" in it.cls or it.rarity == "Gem":
            it.gem_level = self._num(props.get("Level"))
            it.gem_sockets = props.get("Sockets", "").count("G")
        elif it.category:
            self._mods(it, rest)
            self._properties(it, props)
            self._resistances(it)
            self._defaults(it)
        return it

    def _names(self, it, names):
        if len(names) >= 2:
            it.name, it.base = names[0], names[1]
        else:
            it.base = names[0]
        if it.rarity == "Currency":
            return                      # heißt genau so, auch wenn der Name eine Basis enthält
        it.base = re.sub(r"^(Superior|Exceptional) ", "", it.base) if it.base not in self.bases else it.base
        if it.base not in self.bases:
            for b in self.bases_long:      # magische Items: "Crackling Temple Maul of the Brute"
                if re.search(rf"(?<!\w){re.escape(b)}(?!\w)", it.base):
                    if not it.name:
                        it.name = it.base
                    it.base = b
                    break

    @staticmethod
    def _num(s):
        m = re.search(r"-?\d+", (s or "").replace(",", ""))
        return int(m.group()) if m else 0

    # ---------- Modifier ----------
    def _mods(self, it, sections):
        advanced = any(HEADER.match(l) for s in sections for l in s)
        after_ilvl = False
        for sec in sections:
            if any(l.startswith("Item Level:") for l in sec):
                after_ilvl = True
                continue
            if not after_ilvl or not any(sec):
                continue
            has_header = any(HEADER.match(l) for l in sec)
            # Texte zwischen/nach den Modifiern (Flavour, Hilfetexte) sind keine unbekannten Modifier.
            certain = has_header or any(TAG.search(l) for l in sec)
            kind, tier, block = "explicit", None, []
            for line in sec + [None]:
                h = HEADER.match(line) if line else None
                if line is None or h:
                    self._block(it, block, kind, tier, certain, has_header)
                    block = []
                    if h:
                        kind, tier = self._kind(h.group("kind")), int(h["tier"]) if h["tier"] else None
                elif line and not re.match(r"^\(.*\)$", line):
                    block.append(line)
            if not advanced and not certain and it.mods and it.mods[-1].kind == "explicit":
                advanced = True            # restliche Abschnitte ohne Kennzeichnung nur noch still prüfen

    @staticmethod
    def _kind(k):
        for word, kind in (("Fractured", "fractured"), ("Desecrated", "desecrated"), ("Crafted", "crafted"),
                           ("Corrupt", "enchant"), ("Enchant", "enchant"), ("Implicit", "implicit")):
            if word in k:
                return kind
        return "explicit"

    def _block(self, it, lines, kind, tier, certain, advanced):
        i = 0
        while i < len(lines):
            for n in range(min(len(lines) - i, 5), 0, -1):
                chunk, k = [], kind
                for line in lines[i:i + n]:
                    line = OPEN.sub("", line.replace(" — Unscalable Value", ""))
                    while m := TAG.search(line):
                        k = {"added rune": "rune", "mutated": "explicit", "scourge": "explicit"}.get(m[1], m[1])
                        line = line[:m.start()]
                    chunk.append(re.sub(r"(?<=\d),(?=\d{3})", "", ROLL.sub("", line)))
                if self._add(it, "\n".join(chunk), k, tier):
                    if advanced and not any(ROLL.search(l) or OPEN.search(l) for l in lines[i:i + n]):
                        it.mods[-1].fixed = True
                    if advanced:
                        self._note_roll(it.mods[-1], lines[i:i + n])
                    i += n
                    break
            else:
                if certain and not re.match(r"^(?:Forged by|Geschmiedet) .*Aldur", lines[i]):       # Hinweis der Aldur-Runen, kein Modifier
                    it.unknown.append(lines[i])
                i += 1

    @staticmethod
    def _note_roll(mod, lines):
        """Lage des Werts in seinem Bereich merken, z. B. +8(0-20) = 0,4."""
        spots = []
        for v, a, b in re.findall(r"([+-]?\d[\d.,]*)\(([+-]?[\d.]+)[-–—]([+-]?[\d.]+)\)", " ".join(lines)):
            lo, hi = float(a), float(b)
            if hi != lo:
                spots.append(min(1, max(0, (float(v.replace(",", "")) - lo) / (hi - lo))))
        if spots:
            mod.roll = sum(spots) / len(spots)

    def _add(self, it, text, kind, tier):
        if text.startswith("Grants Skill:"):
            kind = "skill"
        hits, inverted = self.stats.match(text)
        if not hits:
            return False
        groups = {h[0] for h in hits}
        if kind not in groups:
            alt = next((g for g in ("explicit", "implicit", "enchant", "rune", "sanctum", "skill", "desecrated",
                                    "fractured", "crafted") if g in groups), None)
            if not alt:
                return False
            chosen = alt
        else:
            chosen = kind
        mine = [h for h in hits if h[0] == chosen]
        key = _key(text)
        if len({h[2] for h in mine}) > 1:      # gleicher Text, aber je nach Item-Art ein anderer Stat
            kind_of = it.category.split(".")[0]
            local = kind_of == "weapon" or (kind_of == "armour" and bool(LOCAL_ARMOUR.search(key)))
            fits = {"weapon": "Weapons", "armour": "Armour", "accessory": "Jewellery", "jewel": "Jewel",
                    "map": "Tablets"}.get(kind_of)
            for want in (("Local",) if local else ()) + (fits, "", "Global"):
                if pick := [h for h in mine if h[2] == want]:
                    mine = pick
                    break
        ids = [h[1] for h in mine]
        if chosen in EXPLICIT_GROUPS:          # "explicit" findet auch gebrochene, gefertigte und entweihte Modifier
            known = {h[1] for h in hits}
            ids = [e if (e := "explicit." + i.split(".", 1)[1]) in known else i for i in ids]
        ids = list(dict.fromkeys(ids))
        nums = mine[0][3]
        value = sum(nums) / len(nums) if nums else None
        if inverted and value is not None:
            value = -value
        lower = inverted and "reduced" in text.lower()
        for m in it.mods:                      # gleicher Stat aus zwei Affixen: die API summiert ihn
            if m.ids and m.ids[0] == ids[0] and value is not None and m.value is not None:
                m.value += value
                m.text = self._merge_text(m.text, text)
                if m.shown and (de := self.shown.get(text)):
                    m.shown = self._merge_text(m.shown, de)
                m.tier = None
                return True
        it.mods.append(Mod(text, kind, value, ids, tier, lower_better=lower, minor=bool(MINOR.search(text)),
                           shown=self.shown.get(text, "")))
        return True

    @staticmethod
    def _merge_text(a, b):
        nb = iter(re.findall(NUM, b))
        def add(m):
            s = float(m.group()) + float(next(nb, 0))
            return ("+" if m.group().startswith("+") else "") + f"{s:g}"
        return re.sub(NUM, add, a)

    # ---------- Waffen- und Rüstungswerte ----------
    def _properties(self, it, props):
        def rng(s):
            return [(float(a) + float(b)) / 2 for a, b in re.findall(r"(\d+)-(\d+)", s.replace(",", ""))]
        found, info = {}, set()                     # info: nur angezeigt, gesucht wird mit dem Hauptwert
        # Trade-Seite rechnet mit voller Qualität, außer das Item ist nicht mehr veränderbar
        q = 1 if it.corrupted else (1 + max(it.quality, 20) / 100) / (1 + it.quality / 100)
        if it.category.startswith("weapon") and "Attacks per Second" in props:
            aps = float(re.search(r"[\d.]+", props["Attacks per Second"]).group())
            phys = sum(rng(props.get("Physical Damage", ""))) * aps * q
            ele = sum(sum(rng(props.get(p, ""))) for p in
                      ("Elemental Damage", "Fire Damage", "Cold Damage", "Lightning Damage")) * aps
            chaos = sum(rng(props.get("Chaos Damage", ""))) * aps
            total = phys + ele + chaos
            main = "dps" if max(phys, ele) < total * 0.75 else "pdps" if phys >= ele else "edps"
            found = {k: v for k, v in (("dps", total), ("pdps", phys), ("edps", ele)) if v}
            if [phys, ele, chaos].count(0) == 2:        # nur eine Schadensart: gesamt wäre derselbe Wert
                found = {k: v for k, v in found.items() if k == main}
            info = set(found) - {main}
        if it.category.startswith("armour"):
            for name, pid in DEFENCES.items():
                if v := self._num(props.get(name)):
                    found[pid] = v * q
        if v := self._num(props.get("Spirit")):
            found["spirit"] = v
        covered = set()
        if {"dps", "pdps", "edps"} & set(found):
            covered.add("dmg")
        if {"ar", "ev", "es", "ward"} & set(found):
            covered.add("def")
        for m in it.mods:
            k = _key(m.text)
            if m.kind == "implicit":
                continue
            if "dmg" in covered and LOCAL_DAMAGE_MOD.match(k):
                m.enabled, m.note = False, "in DPS enthalten"
            elif "def" in covered and LOCAL_DEFENCE_MOD.match(k):
                m.enabled, m.note = False, "in Abwehrwert enthalten"
            elif "spirit" in found and k == "#% increased spirit":
                m.enabled, m.note = False, "in Spirit enthalten"
        if it.rarity not in ("Unique", "Normal") or covered:
            it.mods[:0] = [Mod(PROP_LABEL[p], "prop", round(v, 1), prop=p, enabled=it.rarity != "Normal" and p not in info)
                           for p, v in found.items()]

    # ---------- Elementarwiderstände zusammenfassen ----------
    def _resistances(self, it):
        if it.rarity == "Unique" or not it.category.startswith(("armour", "accessory", "weapon")):
            return
        total, parts = 0, []
        for m in it.mods:
            r = RESIST.match(_key(m.text))
            if not r or m.value is None:
                continue
            what = r.group(1)
            n = 3 if what == "all elemental" else sum(e in what for e in ("fire", "cold", "lightning"))
            if n and "maximum" not in what:
                total += m.value * n
                parts.append((m, "chaos" in what))
        if parts and total > 0:
            for m, has_chaos in parts:
                if not has_chaos:
                    m.enabled = False
                m.note = "in Summe Ele-Res enthalten"
            i = it.mods.index(parts[0][0])
            it.mods.insert(i, Mod("Summe Elementarwiderstände", "pseudo", total,
                                  ["pseudo.pseudo_total_elemental_resistance"]))

    def _defaults(self, it):
        gear = it.rarity not in ("Unique", "Normal") and it.category.startswith(("armour", "accessory", "weapon"))
        for m in it.mods:
            m.key = gear and m.kind in EXPLICIT_GROUPS and bool(KEY.match(m.text))
            if it.rarity == "Unique" and m.fixed and m.kind == "explicit":
                m.enabled, m.note = False, "fester Wert"
            elif m.text.startswith("Allocates "):
                m.enabled, m.note = False, "Salbung, austauschbar"
            elif m.kind in ("rune", "skill") or (m.kind == "implicit" and it.rarity != "Normal"):
                m.enabled = False
                m.note = m.note or {"rune": "Rune, austauschbar", "skill": "Skill der Basis"}.get(m.kind, "Basiswert")
