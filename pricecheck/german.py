"""Deutscher Spielclient: überträgt den kopierten Item-Text ins Englische, damit Parser und Trade-Suche damit arbeiten.

Die Zuordnung in seed/de.json baut tools/build_de.py aus den Stammdaten der Trade-API und den Sprachdaten von
Exiled Exchange 2 (MIT License, Copyright (c) 2020 Alexander Drozdov).
"""
import json
import re
from pathlib import Path

SEED = Path(__file__).with_name("seed") / "de.json"
START = "Gegenstandsklasse:"
NUMBER = r"[+-]?\d+(?:\.\d+)?"
TOKEN = re.compile(rf"(?<![\w.])({NUMBER})(\([^()]*\d[^()]*\))?")            # 94(80-99)
RARITY = {"Normal": "Normal", "Magisch": "Magic", "Selten": "Rare", "Einzigartig": "Unique", "Gemme": "Gem", "Währung": "Currency"}
PROPS = {"Gegenstandsstufe": "Item Level", "Qualität": "Quality", "Rüstung": "Armour", "Ausweichwert": "Evasion Rating",
         "Energieschild": "Energy Shield", "Runenschutz": "Runic Ward", "Blockchance": "Block Chance", "Wille": "Spirit",
         "Physischer Schaden": "Physical Damage", "Elementarschaden": "Elemental Damage", "Feuerschaden": "Fire Damage",
         "Kälteschaden": "Cold Damage", "Blitzschaden": "Lightning Damage", "Chaosschaden": "Chaos Damage",
         "Kritische Trefferchance": "Critical Hit Chance", "Angriffe pro Sekunde": "Attacks per Second",
         "Nachladezeit": "Reload Time", "Stapelgröße": "Stack Size", "Fassungen": "Sockets", "Stufe": "Level",
         "Erfordert": "Requires", "Anforderungen": "Requirements", "Wegsteinlevel": "Waystone Tier"}
FLAGS = {"Verderbt": "Corrupted", "Doppelt verderbt": "Twice Corrupted", "Gespiegelt": "Mirrored"}
KINDS = (("brüchig", "Fractured "), ("entweiht", "Desecrated "), ("angefertigt", "Crafted "), ("verderbnis", "Corruption Enchant "),
         ("verstärkung", "Enchant "), ("implizit", "Implicit "))
TAGS = {"Rune": "rune", "Verstärkung": "enchant", "Verzauberung": "enchant", "implizit": "implicit", "Implizit": "implicit",
        "brüchig": "fractured", "angefertigt": "crafted", "entweiht": "desecrated"}
HEADER = re.compile(r'^\{ ?(?P<kind>[^"(—–]*?)\s*(?:"(?P<name>[^"]*)")?\s*(?:\((?:Level|Rang|Stufe): (?P<tier>\d+)\))?\s*(?:[—–].*)?\}$')
OPEN = re.compile(r"\((?:\.\.\.|…)\)")                    # zufällig aus vielen gewählter Modifier
TAG = re.compile(r" \((rune|added rune|enchant|implicit|desecrated|crafted|fractured|mutated|scourge|" + "|".join(TAGS) + r")\)$")
EXCEPTIONAL = re.compile(r"^Außergewöhnliche[rsnm]? ")
FLIP = (("increased", "reduced"), ("more", "less"), ("faster", "slower"))


def is_german(text):
    return text.lstrip().startswith(START)


def _key(text):
    return re.sub(r"\s+", " ", re.sub(rf"{NUMBER}|[+-]?#", "#", text)).strip().lower()


class German:
    def __init__(self, data=None):
        data = data or json.loads(SEED.read_text("utf8"))
        self.items, self.uniques, self.classes = data["items"], data["uniques"], data["classes"]
        self.local = {v: k for k, v in self.items.items()} | data["also"]
        self.long = sorted((n for n, e in self.items.items() if e in self.classes), key=len, reverse=True)
        self.stats = {}
        for de, en, neg, value in data["stats"]:
            # Zahlen, die fest zum Text gehören, müssen genau stimmen, "#" steht für jede Zahl
            slots = [None if s.endswith("#") else float(s) for s in re.findall(rf"{NUMBER}|[+-]?#", de)]
            self.stats.setdefault(_key(de), []).append((slots, en, neg, value))

    def name(self, english):
        """Deutscher Name für die Anzeige, sonst der englische."""
        return self.local.get(english, english)

    # ---------- Modifier ----------
    def stat(self, text):
        """-> englischer Text mit denselben Werten oder None"""
        tokens = [m for m in TOKEN.finditer(text)]
        plain = TOKEN.sub(lambda m: m[1], text)
        best = None
        for slots, en, neg, value in self.stats.get(_key(plain), ()):
            if len(slots) != len(tokens) or any(s is not None and s != float(t[1]) for s, t in zip(slots, tokens)):
                continue
            exact = sum(s is not None for s in slots)
            if best is None or exact > best[0]:
                best = exact, slots, en, neg, value
        if not best:
            return None
        _, slots, en, neg, value = best
        fill = [t[0] for s, t in zip(slots, tokens) if s is None]
        if len(fill) < en.count("#") and value is not None:
            fill.append(f"{value:g}")
        if len(fill) < en.count("#"):
            return None
        if neg:
            for a, b in FLIP:
                if re.search(rf"\b{a}\b", en):
                    en = re.sub(rf"\b{a}\b", b, en, count=1)
                    break
            else:
                fill = [re.sub(r"^\+?(?=\d)", "-", fill[0])] + fill[1:] if fill else fill
        rest = iter(fill)
        return re.sub(r"\+?#", lambda m: re.sub(r"^(?=\d)", "+", next(rest)) if m[0][0] == "+" else next(rest), en)

    def _block(self, lines, shown):
        """Modifier können mehrere Zeilen lang sein, längste Zuordnung zuerst."""
        out, i = [], 0
        while i < len(lines):
            for n in range(min(len(lines) - i, 5), 0, -1):
                tag, chunk, free = "", [], ""
                for line in lines[i:i + n]:
                    line = re.sub(r" [—–] Nicht skalierbarer Wert", "", line)
                    if OPEN.search(line):
                        free, line = "(...)", OPEN.sub("", line)
                    while m := TAG.search(line):
                        tag, line = TAGS.get(m[1], m[1]), line[:m.start()]
                    line = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", line)
                    chunk.append(re.sub(r"(?<=\d),(?=\d)", ".", line))
                if en := self.stat("\n".join(chunk)):
                    shown[re.sub(r"(?<=\d)\([^()]*\d[^()]*\)", "", en)] = re.sub(r"(?<=\d)\([^()]*\d[^()]*\)", "", "\n".join(chunk))
                    out += [l + free + (f" ({tag})" if tag else "") for l in en.split("\n")]
                    i += n
                    break
            else:
                out.append(lines[i])
                i += 1
        return out

    # ---------- Kopf ----------
    def _base(self, line):
        """-> (englische Basis, deutsche Basis) oder (None, Zeile)"""
        if line in self.items:
            return self.items[line], line
        line = EXCEPTIONAL.sub("", re.sub(r" \(hochwertig\)$", "", line))
        if line in self.items:
            return self.items[line], line
        for b in self.long:                         # magische Items tragen Präfix und Suffix im Namen
            if re.search(rf"(?<!\w){re.escape(b)}(?!\w)", line, re.I):
                return self.items[b], b
        return None, line

    def translate(self, text):
        """-> (englischer Text, {englischer Modifier: deutscher}, deutscher Name, deutsche Basis)"""
        shown = {}
        sections = [s.strip("\n").split("\n") for s in re.split(r"\n-{8}(?=\n|$)", text.replace("\r\n", "\n").strip())]
        rarity, names, cls = "", [], ""
        for line in (l.strip() for l in sections[0]):
            if line.startswith(START):
                cls = line.split(":", 1)[1].strip()
            elif line.startswith("Seltenheit:"):
                rarity = line.split(":", 1)[1].strip()
                rarity = RARITY.get(rarity, rarity)
            elif line and not line.startswith("Du kannst diesen Gegenstand nicht"):
                names.append(line)
        base, base_de = self._base(names[-1]) if names else (None, "")
        name_de = names[0] if names else ""
        en_names = []
        if len(names) > 1:
            unique, bases = names[0], []
            if rarity == "Unique" and (same := self.uniques.get(names[0])):     # die Basis entscheidet, "Atziris Verachtung" gibt es zweimal
                fits = lambda u: base in u[1] or any(self.name(b) == base_de for b in u[1])
                unique, bases = next((u for u in same if fits(u)), same[0])
            en_names.append(unique)
            if base not in bases:                   # ein deutscher Name steht für zwei Basen
                base = next((b for b in bases if self.name(b) == base_de), base)
        elif base and rarity == "Magic":
            en_names.append(names[0])               # voller magischer Name, nur für die Anzeige
        en_names.append(base or base_de)
        out = [[f"Item Class: {self.classes.get(base) or ('Skill Gems' if rarity == 'Gem' else cls)}", f"Rarity: {rarity}", *en_names]]
        mods = False
        for sec in sections[1:]:
            lines, block = [], []
            level = any(l.startswith("Gegenstandsstufe:") for l in sec)
            for line in (l.rstrip() for l in sec):
                h, p = HEADER.match(line), re.match(r"^([A-ZÄÖÜ][\wäöüß ]+): ?(.*)$", line)
                if line in FLAGS:
                    line = FLAGS[line]
                elif re.match(r"^Nicht identifiziert(?: \(.*\))?$", line):
                    line = "Unidentified"
                elif h:
                    kind = next((k for w, k in KINDS if w in h["kind"].lower()), "")
                    line = "{ " + kind + "Modifier" + (f' "{h["name"]}"' if h["name"] else "") + (f' (Tier: {h["tier"]})' if h["tier"] else "") + " }"
                elif not mods and p and p[1] in PROPS:
                    v = re.sub(r"(?<=\d)[.,](?=\d{3}(?!\d))", "", p[2])
                    line = f"{PROPS[p[1]]}: {re.sub(r'(?<=[0-9]),(?=[0-9])', '.', v)}"
                elif mods and line and not re.match(r"^\(.*\)$", line):
                    block.append(line)
                    continue
                lines += self._block(block, shown) + [line]
                block = []
            out.append(lines + self._block(block, shown))
            mods = mods or level
        return "\n--------\n".join("\n".join(s) for s in out), shown, name_de, base_de
