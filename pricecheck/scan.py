"""Liest Belohnungen (z. B. an Expeditions-Remnants) per Windows-Texterkennung und sucht ihre Kurse."""
import difflib
import json
import re
import subprocess
import threading
import unicodedata
from pathlib import Path

from .i18n import t


class ScanError(Exception):
    pass


class Lines(list):
    """Erkannte Texte in Lesereihenfolge, dazu die Stücke mit Position und die Vergrößerung vor der Erkennung."""
    raw, scale = (), 1.0


class Ocr:
    """Hält einen PowerShell-Prozess offen, damit ein Scan nicht jedes Mal neu starten muss."""

    def __init__(self):
        self.proc, self.lock = None, threading.Lock()

    def start(self):
        if self.proc is None or self.proc.poll() is not None:
            self.proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(Path(__file__).with_name("ocr.ps1"))],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf8",
                creationflags=subprocess.CREATE_NO_WINDOW)

    def read(self, left, top, right, bottom, factor=1.6, again=False):
        """again: einen Ausschnitt der letzten Aufnahme noch einmal lesen, Koordinaten darin statt auf dem Bildschirm."""
        r = self._ask(f"{'alt' if again else 'neu'} {left} {top} {right - left} {bottom - top} {factor:.3f}")
        out = Lines(in_order(r.get("lines") or []))
        out.raw, out.scale = r.get("lines") or [], r.get("scale") or 1.0
        return out

    def picture(self, factor=2.0, file=""):
        """Zeilen des Bilds in der Zwischenablage (file: nur für Tests)."""
        return in_order(self._ask(f"bild {factor:.3f} {file}".strip()).get("lines") or [])

    def bright(self, spots, width, height):
        """Helligkeit gleich großer Ausschnitte der letzten Aufnahme, je Ausschnitt eine Liste von Zeilen."""
        cells = self._ask(f"hell {width} {height} " + " ".join(f"{x},{y}" for x, y in spots))["cells"]
        return [[list(bytes.fromhex(c[i:i + 2 * width])) for i in range(0, len(c), 2 * width)] for c in cells]

    def _ask(self, command):
        with self.lock:
            self.start()
            proc = self.proc
            guard = threading.Timer(20, proc.kill)
            guard.start()
            try:
                proc.stdin.write(command + "\n")
                proc.stdin.flush()
                line = proc.stdout.readline()
            except OSError:
                line = ""
            finally:
                guard.cancel()
        if not line:
            raise ScanError(t("Die Windows-Texterkennung antwortet nicht."))
        r = json.loads(line)
        if r.get("error"):
            raise ScanError(t(r["error"]))
        return r

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.stdin.close()


def _rows(lines):
    rows = []
    for l in sorted(lines, key=lambda l: l["y"]):
        if rows and l["y"] - rows[-1][0]["y"] < max(l["h"], rows[-1][0]["h"]) * 0.6:
            rows[-1].append(l)
        else:
            rows.append([l])
    return [sorted(row, key=lambda l: l["x"]) for row in rows]


def in_order(lines):
    """Erkannte Zeilen so sortieren, wie man sie liest: von oben nach unten, auf gleicher Höhe von links."""
    return [l["t"] for row in _rows(lines) for l in row]


def _norm(s):
    s = s.lower().replace("’", "'").replace("`", "'").replace("ß", "ss")
    s = unicodedata.normalize("NFKD", s)                   # ä -> a: die englische Texterkennung verliert Umlaute ohnehin
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9' ]", " ", s)).strip()


QTY = re.compile(r"^\s*(\d{1,4})\s*[x×]\s+|\s+[x×]\s*(\d{1,4})\s*$|^\s*(\d{1,4})\s+(?=[A-Za-z])", re.I)


# "Skill: Rain of Blades", "Support: Runic Infusion". Der Doppelpunkt wird mal als Strichpunkt oder Punkt gelesen.
GEM = re.compile(r"^\s*[^\W\d]{4,18}\s*[:;.]\s*(.*)$")
HEAP = {"pile", "haufen", "stapel"}


def _join(lines):
    """Die Texterkennung trennt "Skill:" manchmal vom Namen, der dann als nächstes Stück folgt."""
    out = []
    for line in lines:
        if out and (m := GEM.match(out[-1])) and not m[1]:
            out[-1] += " " + line
        else:
            out.append(line)
    return out


def _closest(text, keys):
    return text if text in keys else next(iter(difflib.get_close_matches(text, keys, 1, 0.86)), None)


def _stones(gems, german):
    names = {_norm(de): en for de, en in (german or {}).items() if en in gems}
    names.update({_norm(n): n for n in gems})
    return names


# Eigene Zeile "Level: 17". "Requires: Level 72" ist das Charakterlevel und darf nicht passen, daher der Doppelpunkt.
LEVEL = re.compile(r"^\s*(?:Level|Stufe)\s*[:;.]\s*([\dIlO|]{1,2})\s*$", re.I)


def hovered_gem(lines, point, gems, german=None):
    """-> (Name, Level) der Gemme in der Zeile unter der Maus. Level 0, wenn kein Fenster mit Level zu sehen ist.
    Der Name kommt aus der Liste, denn den verzierten Titel des Fensters erkennt Windows nicht zuverlässig."""
    y, best = point[1] * lines.scale, None
    stones = _stones(set(gems), german)
    for row in _rows(lines.raw):
        for l, after in zip(row, row[1:] + [None]):
            m = GEM.match(l["t"])
            name = m and (m[1] or after and after["t"])         # "Skill:" und Name können getrennt erkannt sein
            if name and (key := _closest(_norm(name), stones)):
                away = abs(l["y"] + l["h"] / 2 - y)
                if away < 1.7 * l["h"] and (not best or away < best[0]):
                    best = away, stones[key]
    if not best:
        return None
    levels = {int(m[1].translate(str.maketrans("IlO|", "1101"))) for l in lines.raw if (m := LEVEL.match(l["t"]))}
    level = levels.pop() if len(levels) == 1 else 0             # mehrdeutig: lieber keines als ein falsches
    return best[1], level if level <= 40 else 0


def find_items(lines, ids, german=None, gems=()):
    """-> [(Name, Menge)] für jede Zeile, die im Wesentlichen aus einem bekannten Item-Namen besteht.
    Menge 0: ein Haufen unbekannter Größe ("Verisium Pile"). gems: Gemmen, sie zählen nur mit "Skill:" oder ähnlichem davor."""
    german = german or {}
    names = {_norm(de): en for de, en in german.items() if en in ids}
    names.update({_norm(n): n for n in ids if n})
    stones = _stones(set(gems), german)
    keys = list(names)
    out = []
    for line in _join(lines):
        if (m := GEM.match(line)) and (key := _closest(_norm(m[1]), stones)) and re.findall(r"\d+", key) == re.findall(r"\d+", _norm(m[1])):
            out.append((stones[key], 1))
            continue
        m = QTY.search(line)
        qty = int(next(g for g in m.groups() if g)) if m else 1
        text = _norm(line[:m.start()] + " " + line[m.end():] if m else line)
        if len(text) < 5:
            continue
        key = text if text in names else None
        if not key:
            inside = [k for k in keys if len(k) >= 6 and len(k) >= 0.6 * len(text) and k in text]
            key = max(inside, key=len) if inside else next(iter(difflib.get_close_matches(text, keys, 1, 0.86)), None)
        # Stufen ("Level 12") müssen exakt stimmen, sonst wäre der Preis ein anderer.
        if key and re.findall(r"\d+", key) == re.findall(r"\d+", text):
            heap = not m and HEAP & (set(text.split()) - set(key.split()))
            out.append((names[key], 0 if heap else max(qty, 1)))
    return out


# ---------- Currency Exchange ----------
# Links im Fenster stehen die Gruppen untereinander. Sie verraten es auch dann, wenn man nur wenige Items besitzt.
SIDEBAR = {"all", "owned", "popular", "currency", "essences", "delirium", "breach", "abyss", "atziri's temple", "fragments", "runes", "ritual",
           "soul cores", "idols", "uncut gems", "expedition", "gems", "verisium", "forgemarks"}
GRADE = {"lesser", "greater", "perfect", "ancient", "geringere", "geringerer", "grossere", "grosserer", "perfekte", "perfekter"}


def _exact(text, names, keys):
    """Hier zählt nur der ganze Name, und die Güte muss stimmen: Greater und Perfect kosten völlig verschieden."""
    if text in names:
        return names[text]
    for k in difflib.get_close_matches(text, keys, 3, 0.9):
        if re.findall(r"\d+", k) == re.findall(r"\d+", text) and GRADE & set(k.split()) == GRADE & set(text.split()):
            return names[k]
    return None


def _pieces(lines):
    """Zusammenhängende Wörter mit Position. Große Lücken trennen: Stückzahl, Name und das nächste Feld landen sonst in einer Zeile."""
    out = []
    for l in lines.raw:
        row = []
        for w in l.get("w") or [[l["t"], l["x"], l["y"], 0, l["h"]]]:
            if row and w[1] - row[-1][1] - row[-1][3] > max(w[4], row[-1][4]):
                out.append(row)
                row = []
            row.append(w)
        out.append(row)
    return out


def _mid(values):
    return sorted(values)[len(values) // 2]


def exchange(lines, ids, german=None):
    """Auswahlfenster des Currency Exchange -> [(Name, rechter Rand, unterer Rand des Felds)] in Bildpunkten, der Spaltenabstand und der
    linke Rand des Fensters, oder ([], 0, 0), wenn es nicht zu sehen ist. Die Maße der Felder folgen aus dem Abstand der Spalten."""
    names = {_norm(de): en for de, en in (german or {}).items() if en in ids}
    names.update({_norm(n): n for n in ids if n})
    keys = list(names)
    # Am Anfang kann ein Krümel vom Symbol oder die Stückzahl kleben, deshalb auch ohne die ersten Wörter probieren
    starts = [[(_norm(" ".join(w[0] for w in row[k:])), row[k][1], _mid([w[2] + w[4] / 2 for w in row[k:]]), _mid([w[4] for w in row[k:]]))
               for k in range(min(3, len(row)))] for row in _pieces(lines)]
    side = [s[0][1] for s in starts if s[0][0] in SIDEBAR]
    side_x = _mid(side) if side else 0
    side = [x for x in side if abs(x - side_x) < 20 * lines.scale]
    found, seconds = [], [s for row in starts for s in row if len(s[0]) > 2]

    def read(text, *more):
        return _exact(text, names, keys) if len(text) >= 5 else None
    for row in starts:
        hit = next(((n, x, y, h) for t, x, y, h in row if t in names and (n := names[t])), None)
        if not hit:                                         # lange Namen stehen in zwei Zeilen
            hit = next(((n, x, (y + y2) / 2, h) for near in (False, True) for t, x, y, h in row if len(t) > 2 for t2, x2, y2, h2 in seconds
                        if 0.9 * h < y2 - y < 1.9 * max(h, h2) and abs(x2 - x) < 1.2 * h
                        and (n := read(t + " " + t2) if near else names.get(t + " " + t2))), None)
        if not hit:
            hit = next(((n, x, y, h) for t, x, y, h in row if (n := read(t))), None)
        if hit:
            found.append(hit)
    if not found or not (len(side) >= 6 or len(found) >= 6):
        return [], 0, 0
    size = _mid([f[3] for f in found])
    gaps = [b - a for a in (f[1] for f in found) for b in (f[1] for f in found) if 11 * size < b - a < 21 * size]
    if gaps:
        pitch = _mid(gaps)
    elif len(side) >= 6:                                    # nur eine Spalte belegt: Abstand zu den Gruppen links
        pitch = (_mid([f[1] for f in found]) - side_x) / 1.098
    else:
        return [], 0, 0                                     # eine einzelne Spalte ohne das Fenster ist eine andere Liste
    first = _mid([f[1] for f in found])
    out = []
    for name, x, y, _ in found:
        col = first + round((x - first) / pitch) * pitch
        if abs(x - col) < 0.15 * pitch:                     # sonst Text, der zufällig so heißt
            out.append((name, (col + 0.77 * pitch) / lines.scale, (y + 0.088 * pitch) / lines.scale))
    edge = _mid(side) if len(side) >= 6 else min(f[1] for f in found) - 1.1 * pitch
    return out, pitch / lines.scale, max(0, (edge - 0.1 * pitch) / lines.scale)


def read_exchange(ocr, rect, lines, ids, german=None):
    """Exchange suchen und, wenn es da ist, nur das Fenster noch einmal in der besten Größe lesen: das findet, was im Gesamtbild fehlte."""
    spots, pitch, left = exchange(lines, ids, german)
    if not spots:
        return [], 0, set()
    width, height = rect[2] - rect[0], rect[3] - rect[1]
    left = int(left)
    close = ocr.read(left, 0, min(width, int(left + 4.3 * pitch)), height, max(1.0, min(2.2, 475 / pitch)), True)
    for name, x, y in exchange(close, ids, german)[0]:
        x += left
        near = [s for s in spots if abs(s[1] - x) < 0.3 * pitch and abs(s[2] - y) < 0.1 * pitch]
        spots = [s for s in spots if s not in near] + [(name, x, y)]
    return spots, pitch, missing(ocr, spots, pitch, lines, close)


def _digit(cell, pitch):
    """Steht oben links im Symbol eine Ziffer? Der Ausschnitt wird am hellen Rahmen des Felds ausgerichtet, dann zählen helle Punkte
    mit tiefschwarzem Rand: So zeichnet das Spiel Zahlen, die Symbole haben an dieser Stelle keinen."""
    e, wide, high = pitch / 297, len(cell[0]), len(cell)
    step = max(1, round(1.4 * e))

    def edge(lines, first, last):                           # durchgehend hell und gleich danach dunkel
        return max(range(int(first * e), int(last * e)), key=lambda i: sorted(lines[i])[len(lines[i]) // 5] - sum(lines[i + step]) / len(lines[i + step]))
    left = edge([[row[x] for row in cell[int(30 * e):int(44 * e)]] for x in range(wide)], 7, 18)
    top = edge([row[int(16 * e):int(30 * e)] for row in cell], 16, 30)
    xs = range(left + round(2.5 * e), left + round(7 * e) + 1)
    ys = range(top + round(4 * e), min(high, top + round(18 * e)))
    r, n = max(1, round(2.2 * e)), 0
    for y in ys:
        for x in xs:
            if cell[y][x] >= 170 and min(min(row[max(0, x - r):x + r + 1]) for row in cell[max(0, y - r):y + r + 1]) <= 42:
                n += 1
    return n > 0.145 * len(xs) * len(ys)


def missing(ocr, spots, pitch, lines, close):
    """Namen der Items ohne Bestand. Das Spiel schreibt die Stückzahl oben links ins Symbol, ohne Bestand steht dort nichts.
    Unter "Popular" fehlt sie immer: Dort zählt, ob dasselbe Item weiter unten noch einmal mit Stückzahl steht."""
    at = [(int(x - pitch), int(y - 0.25 * pitch)) for _, x, y in spots]
    cells = ocr.bright(at, round(0.11 * pitch), round(0.16 * pitch))
    owned = {s[0] for s, c in zip(spots, cells) if _digit(c, pitch)}
    if not owned:                                           # gar keine Zahl: nur grau, wenn hier welche stehen müssten
        words = [s.lower().split() for s in (*lines, *close)]
        popular = any(_norm(" ".join(w[0] for w in row)) in ("popular", "beliebt") and row[0][1] > pitch * close.scale for row in _pieces(close))
        if not any("have" in w or "habe" in w for w in words) or popular:
            return set()
    return {s[0] for s in spots} - owned
