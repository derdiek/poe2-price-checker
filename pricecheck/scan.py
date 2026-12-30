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
        return in_order(r.get("lines") or [])

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.stdin.close()


def in_order(lines):
    """Erkannte Zeilen so sortieren, wie man sie liest: von oben nach unten, auf gleicher Höhe von links."""
    rows = []
    for l in sorted(lines, key=lambda l: l["y"]):
        if rows and l["y"] - rows[-1][0]["y"] < max(l["h"], rows[-1][0]["h"]) * 0.6:
            rows[-1].append(l)
        else:
            rows.append([l])
    return [l["t"] for row in rows for l in sorted(row, key=lambda l: l["x"])]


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


def find_items(lines, ids, german=None, gems=()):
    """-> [(Name, Menge)] für jede Zeile, die im Wesentlichen aus einem bekannten Item-Namen besteht.
    Menge 0: ein Haufen unbekannter Größe ("Verisium Pile"). gems: Gemmen, sie zählen nur mit "Skill:" oder ähnlichem davor."""
    german = german or {}
    names = {_norm(de): en for de, en in german.items() if en in ids}
    names.update({_norm(n): n for n in ids if n})
    gems = set(gems)
    stones = {_norm(de): en for de, en in german.items() if en in gems}
    stones.update({_norm(n): n for n in gems})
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
