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

    def read(self, left, top, right, bottom):
        with self.lock:
            self.start()
            proc = self.proc
            guard = threading.Timer(20, proc.kill)
            guard.start()
            try:
                proc.stdin.write(f"{left} {top} {right - left} {bottom - top}\n")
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
        out = Lines(in_order(r.get("lines") or []))
        out.raw, out.scale = r.get("lines") or [], r.get("scale") or 1.0
        return out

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
COUNT = re.compile(r"^[\dIil|][\dIil|/,.]*\s+(?=[^\W\d])")          # Stückzahl am Symbol, oft falsch gelesen: "2i Greater Orb of"
GRADE = {"lesser", "greater", "perfect", "ancient", "geringere", "geringerer", "grossere", "grosserer", "perfekte", "perfekter"}


def _exact(text, names, keys):
    """Hier zählt nur der ganze Name, und die Güte muss stimmen: Greater und Perfect kosten völlig verschieden."""
    if text in names:
        return names[text]
    for k in difflib.get_close_matches(text, keys, 3, 0.9):
        if re.findall(r"\d+", k) == re.findall(r"\d+", text) and GRADE & set(k.split()) == GRADE & set(text.split()):
            return names[k]
    return None


def exchange(lines, ids, german=None):
    """Auswahlfenster des Currency Exchange -> [(Name, rechter Rand, unterer Rand des Felds)] in Bildpunkten und der Spaltenabstand,
    oder ([], 0), wenn es nicht zu sehen ist. Die Maße der Felder folgen aus dem Abstand der Spalten."""
    names = {_norm(de): en for de, en in (german or {}).items() if en in ids}
    names.update({_norm(n): n for n in ids if n})
    keys = list(names)
    pieces = []
    for l in lines.raw:
        m = COUNT.match(l["t"])
        # Steht die Stückzahl mit davor, beginnt das Stück am Rand des Felds statt am Namen
        pieces.append({"t": _norm(l["t"][m.end():] if m else l["t"]), "x": None if m else l["x"], "left": l["x"], "y": l["y"] + l["h"] / 2, "h": l["h"]})
    side = sorted(p["left"] for p in pieces if p["t"] in SIDEBAR)
    side_x = side[len(side) // 2] if side else 0
    side = [x for x in side if abs(x - side_x) < 20 * lines.scale]
    found = []
    for p in pieces:
        if len(p["t"]) < 5 or p["h"] > 60 * lines.scale:
            continue
        name, y, x = _exact(p["t"], names, keys), p["y"], p["x"]
        if not name:                                        # lange Namen stehen in zwei Zeilen
            for q in pieces:
                if 0.7 * p["h"] < q["y"] - p["y"] < 2.1 * max(p["h"], q["h"]) and abs(q["left"] - p["left"]) < 5 * p["h"]:
                    if name := _exact(p["t"] + " " + q["t"], names, keys):
                        y, x = (p["y"] + q["y"]) / 2, x if q["x"] is None else q["x"]
                        break
        if name:
            found.append((name, x, p["left"], y, p["h"]))
    cols = []                                               # linke Kante der Namen je Spalte
    for x in sorted(f[1] for f in found if f[1] is not None):
        if cols and x - cols[-1][-1] < 20 * lines.scale:
            cols[-1].append(x)
        else:
            cols.append([x])
    cols = [sorted(c)[len(c) // 2] for c in cols]
    if not cols or not (len(side) >= 6 or len(found) >= 6 and len(cols) >= 2):
        return [], 0
    gaps = [b - a for a, b in zip(cols, cols[1:])]
    pitch = min(gaps) if gaps else (cols[0] - side_x) / 1.098 if len(side) >= 6 and cols[0] > side_x else 15.5 * found[0][4]
    out = []
    for name, x, left, y, _ in found:
        col = min(cols, key=lambda c: abs(c - (left + 0.187 * pitch if x is None else x)))
        out.append((name, (col + 0.77 * pitch) / lines.scale, (y + 0.088 * pitch) / lines.scale))
    return out, pitch / lines.scale
