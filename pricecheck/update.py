"""Update: neueste Version und Neuigkeiten bei derdiek.de erfragen, auf Knopfdruck laden, prüfen und die exe ersetzen."""
import ctypes
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

from . import trade
from .version import VERSION

SITE = "https://derdiek.de/poe2/"
LIMIT = 80 * 2**20
FLAG = "--updated"                      # so startet das Update die neue exe


class UpdateError(Exception):
    """code: damaged, folder oder start"""


def number(version):
    return tuple(int(n) for n in version.split("."))


def _get(url):
    # Ohne Programmversion oder andere Angaben. Der Server sieht nur, was jeder Seitenaufruf zeigt.
    r = trade._opener.open(urllib.request.Request(SITE + url, headers={"User-Agent": "PoE2PriceChecker"}), timeout=20)
    if not r.geturl().startswith(SITE):
        r.close()
        raise UpdateError("damaged")
    return r


def check():
    """-> Angaben zur neuesten Version, dazu 'new' und die Neuigkeiten seit der laufenden Version"""
    with _get("download/update.php") as r:
        d = json.loads(r.read(200_000))
    version = str(d["version"])
    if not re.fullmatch(r"\d{1,4}(\.\d{1,4}){1,3}", version) or d["file"] != f"PoE2PriceChecker-{version}.zip" \
            or not re.fullmatch(r"[0-9a-f]{64}", str(d["sha256"])) or not 0 < int(d["size"]) <= LIMIT:
        raise UpdateError("damaged")
    notes = []
    for n in d.get("notes") or []:
        if re.fullmatch(r"\d+(\.\d+)+", str(n.get("version"))) and number(n["version"]) > number(VERSION):
            notes.append((n["version"], {k: [str(x)[:200] for x in n.get(k) or []][:6] for k in ("de", "en")}))
    return {"version": version, "file": d["file"], "size": int(d["size"]), "sha256": d["sha256"],
            "new": number(version) > number(VERSION), "notes": notes[:4]}


def download(info, progress=lambda part: None):
    """-> Inhalt der neuen exe. Größe und Prüfsumme müssen stimmen."""
    data = bytearray()
    with _get("download/zip.php?f=" + info["file"]) as r:
        while block := r.read(2**16):
            data += block
            if len(data) > info["size"]:
                raise UpdateError("damaged")
            progress(len(data) / info["size"])
    if len(data) != info["size"] or hashlib.sha256(data).hexdigest() != info["sha256"]:
        raise UpdateError("damaged")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            exes = [i for i in z.infolist() if i.filename.lower().endswith(".exe")]
            if len(exes) != 1 or exes[0].file_size > LIMIT:
                raise UpdateError("damaged")
            exe = z.read(exes[0])
    except zipfile.BadZipFile:
        raise UpdateError("damaged") from None
    if exe[:2] != b"MZ":
        raise UpdateError("damaged")
    return exe


def can_replace():
    return bool(getattr(sys, "frozen", False)) and sys.platform == "win32"


def _side(exe, kind):
    return exe.with_name(f"{exe.stem}.{kind}.exe")


def install(data, exe=None, start=None):
    """Laufende exe umbenennen, neue an ihre Stelle legen und starten. Klappt etwas nicht, kommt die alte zurück."""
    exe, start = Path(exe or sys.executable), start or _start
    new, old = _side(exe, "new"), _side(exe, "old")
    try:
        old.unlink(missing_ok=True)
        new.write_bytes(data)
        os.replace(exe, old)            # eine laufende exe lässt sich umbenennen, aber nicht überschreiben
    except OSError:
        _remove(new)
        raise UpdateError("folder") from None
    try:
        os.replace(new, exe)
        start(exe)
    except (OSError, UpdateError):
        _remove(exe)
        try:
            os.replace(old, exe)
        except OSError:
            pass
        _remove(new)
        raise UpdateError("start") from None


def _start(exe):
    env = {k: v for k, v in os.environ.items() if not k.startswith("_PYI_")}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    k32 = ctypes.windll.kernel32
    k32.SetDllDirectoryW(None)          # sonst sucht die neue exe ihre DLLs im Ordner der alten
    try:
        p = subprocess.Popen([str(exe), FLAG], cwd=exe.parent, env=env, close_fds=True)
    finally:
        k32.SetDllDirectoryW(getattr(sys, "_MEIPASS", None))
    for _ in range(20):                 # sie wartet, bis diese Version zu ist; endet sie vorher, stimmt etwas nicht
        time.sleep(.2)
        if p.poll() is not None:
            raise UpdateError("start")


def _remove(path):
    try:
        path.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def clean_up(exe=None):
    """Reste des letzten Updates löschen. Die alte exe ist noch kurz gesperrt."""
    exe = Path(exe or sys.executable)
    left = [_side(exe, "old"), _side(exe, "new")]

    def work():
        for _ in range(60):
            if all([_remove(p) for p in left]):
                return
            time.sleep(1)
    if can_replace() or exe != Path(sys.executable):
        th = threading.Thread(target=work, daemon=True)
        th.start()
        return th
