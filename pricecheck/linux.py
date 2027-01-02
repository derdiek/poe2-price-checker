"""Linux-Anbindung mit denselben Funktionen wie win.py. Ohne Taste im Spiel und ohne Bildschirm lesen: Beides geht unter
Wayland nicht allgemein. Dafür wird die Zwischenablage beobachtet, im Spiel reicht dann Strg+C."""
import os
import sys
import tkinter as tk
import webbrowser
from pathlib import Path

from .i18n import t

SCREEN = False          # keine Taste, kein Lesen vom Bildschirm
_root = _lock = None
CERTS = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/ca-bundle.pem", "/etc/ssl/cert.pem")

if getattr(sys, "frozen", False) and "SSL_CERT_FILE" not in os.environ:      # das fertige Programm kennt nur den Ort von Ubuntu
    _found = next((p for p in CERTS if os.path.exists(p)), None)
    if _found:
        os.environ["SSL_CERT_FILE"] = _found


def attach(root):
    """Fenster, über das Zwischenablage, Maus und Bildschirmgröße abgefragt werden. -> passende Schriftart"""
    global _root
    _root = root
    try:
        root.icon = tk.PhotoImage(master=root, file=str(Path(__file__).with_name("icon.png")))
        root.iconphoto(True, root.icon)
    except tk.TclError:
        pass
    from tkinter import font
    have = set(font.families(root))
    return next((f for f in ("Noto Sans", "Ubuntu", "Cantarell", "DejaVu Sans", "Liberation Sans") if f in have), "TkDefaultFont")


def open_url(url):
    """Der Browser darf nicht die mitgelieferten Bibliotheken des Programms benutzen."""
    now = os.environ.get("LD_LIBRARY_PATH")
    before = os.environ.get("LD_LIBRARY_PATH_ORIG")
    try:
        if getattr(sys, "frozen", False):
            os.environ.pop("LD_LIBRARY_PATH", None)
            if before:
                os.environ["LD_LIBRARY_PATH"] = before
        webbrowser.open(url)
    finally:
        if now is not None:
            os.environ["LD_LIBRARY_PATH"] = now


# ---------- Zwischenablage ----------
def get_clipboard():
    for kind in ("UTF8_STRING", "STRING"):
        try:
            return _root.clipboard_get(type=kind)
        except (tk.TclError, UnicodeError):
            pass
    return None


def has_picture():
    return False            # die Texterkennung gibt es nur unter Windows


def set_clipboard(text):
    _root.clipboard_clear()
    _root.clipboard_append(text)


def clipboard_stamp():
    """Ändert sich bei jedem Kopieren, auch wenn der Text gleich bleibt. None: das System verrät es nicht."""
    try:
        return _root.clipboard_get(type="TIMESTAMP")
    except (tk.TclError, UnicodeError):
        return None


class Clipboard:
    """Meldet frisch kopierte Texte. Was schon beim Start da war, zählt nicht."""
    AGAIN = 5           # so lange (s) gilt derselbe Text als dieselbe Kopie, denn Verwaltungsprogramme kopieren ihn nach

    def __init__(self, now, stamp=clipboard_stamp, text=get_clipboard):
        self.stamp, self.text = stamp, text
        self.last, self.old, self.since = stamp(), text(), now

    def fresh(self, now):
        stamp = self.stamp()
        if stamp is not None and stamp == self.last:
            return None
        text = self.text()
        known = text == self.old and (stamp is None or now - self.since < self.AGAIN)
        self.last = stamp
        if not text or known:
            return None
        self.old, self.since = text, now
        return text


# ---------- Maus, Bildschirm, Fenster ----------
def cursor():
    return _root.winfo_pointerxy()


def toplevel_hwnd(widget_id):
    return widget_id


def window_rect(hwnd):
    try:
        w = _root.nametowidget(_root.winfo_pathname(hwnd)).winfo_toplevel()
    except (tk.TclError, KeyError):
        return 0, 0, 0, 0
    x, y = w.winfo_rootx(), w.winfo_rooty()
    return x, y, x + w.winfo_width(), y + w.winfo_height()


def monitor_rect(x, y):
    l, top = _root.winfo_vrootx(), _root.winfo_vrooty()
    return l, top, l + _root.winfo_vrootwidth(), top + _root.winfo_vrootheight()


def monitor_area(x, y):
    _, top, _, bottom = monitor_rect(x, y)
    return top, bottom


def on_screen(x, y):
    l, top, r, bottom = monitor_rect(x, y)
    return l <= x < r and top <= y < bottom


def foreground():
    return None


def is_own(hwnd):
    return True


def modifier_down(hotkey):
    return False


def mouse_down():
    return False


def hold_name(hotkey):
    return hotkey


def parse_hotkey(s):
    return 0, 0


def _nothing(*_):
    return False


focus = never_activate = click_without_focus = hide_from_capture = is_game = is_cloud = _nothing


# ---------- Programmstart ----------
def set_dpi_aware():
    pass


def single_instance(wait=0):
    global _lock
    import fcntl
    from .paths import DATA
    _lock = open(DATA / "lock", "w")
    try:
        fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def message(text):
    from tkinter import messagebox
    r = tk.Tk()
    r.withdraw()
    messagebox.showinfo("LootScale", text, parent=r)
    r.destroy()
