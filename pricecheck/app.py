"""Hauptfenster (Einstellungen) und Overlay (Ergebnis)."""
import copy
import json
import queue
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import ttk

from . import compare as cmp, finder, i18n, link, scan, trade, update
from .german import is_german
from .i18n import decimal, t
from .item import DETAILS, PROP_LABEL, Mod, ParseError, Parser
from .paths import DATA
from .system import win
from .version import VERSION

CONFIG = DATA / "config.json"
DEFAULTS = {"league": "", "hotkey": "Ctrl+E", "discount": 10, "status": "securable", "base_only": False,
            "scrap_below": 1.0, "close": "time", "hide_after": 3.0, "updates": True, "language": "", "positions": {}, "config_version": 2,
            "cloud": False, "code": "", "watch": True}
STATUS = {"Sofortkauf": "securable", "Sofortkauf + Handel": "available", "Alle (auch offline)": "any"}
UPDATE_ERROR = {"net": "Der Download hat nicht geklappt. Versuch es später noch einmal.",
                "damaged": "Die geladene Datei ist unvollständig oder verändert. Es wurde nichts installiert.",
                "folder": "In den Ordner des Tools kann nicht geschrieben werden. Lade die neue Version bitte von Hand.",
                "start": "Die neue Version startet nicht. Du benutzt weiter die bisherige."}
DISCOUNTS = (0, 5, 10, 15, 20, 25, 30, 40, 50)

BG, PANEL, LINE = "#15130f", "#1f1c16", "#3a3428"
TEXT, DIM, GOLD, WARN = "#e6dfd0", "#978d79", "#d8b36a", "#e0885a"
SCRAP, GREEN = "#e5645a", "#7fd67f"
VERDICT = {"scrap": ("VERSCHROTTEN", SCRAP), "maybe_scrap": ("EHER VERSCHROTTEN", WARN), "keep": ("ABWÄGEN", GREEN)}
SURE = {3: ("hoch", GREEN), 2: ("mittel", "#f2dc4e"), 1: ("niedrig", SCRAP)}
RARITY = {"Normal": "#d0d0d0", "Magic": "#8f8fff", "Rare": "#ffff77", "Unique": "#d9793a", "Gem": "#1ba29b"}
FONT = "Segoe UI"


def match_color(ok, n):
    """Grün: alle gesuchten Werte passen, gelb: die meisten, rot: weniger als 60 %."""
    return GREEN if ok >= n else SURE[2][1] if ok >= n * .6 else SCRAP


WIDTH = 500
HISTORY = 10
RESERVE = 4         # so viele Prüfungen lässt die Belohnungsliste für Items übrig
PAUSE = 15          # längere Wartezeiten (s) überbrückt die Belohnungsliste nicht
CLOSE = ("time", "release", "never")
CLIP = 500          # so oft (ms) sieht die Linux-Version nach, ob ein Item kopiert wurde
GRACE = 0.25        # beim Schließen durch Loslassen: Zeit, um mit der Maus ins Fenster zu kommen oder kurz hinauszurutschen
SPARE = 2           # so viele Prüfungen lassen die Vergleiche der Item-Suche übrig
FEW = 3             # ab so wenigen freien Prüfungen warnt das Preisfenster
FADED = 0.75        # Deckkraft, solange die Maus nicht im Fenster ist



def load_config():
    cfg = dict(DEFAULTS)
    try:
        saved = json.loads(CONFIG.read_text("utf8"))
        cfg.update({k: v for k, v in saved.items() if k in DEFAULTS})
        if "close" not in saved and saved.get("hide_after") == 0:       # bis 0.9.16 stand 0 für „bleibt offen“
            cfg["close"] = "never"
        # Bis 0.9.6 war Alt+D Standard. D ist bei WASD-Steuerung eine Lauftaste und schließt die Truhe.
        if "config_version" not in saved and str(cfg["hotkey"]).replace(" ", "").lower() == "alt+d":
            cfg["hotkey"] = DEFAULTS["hotkey"]
    except (OSError, ValueError, AttributeError):
        pass
    try:
        win.parse_hotkey(cfg["hotkey"])
    except (ValueError, AttributeError):
        cfg["hotkey"] = DEFAULTS["hotkey"]
    pos = cfg["positions"] if isinstance(cfg["positions"], dict) else {}
    cfg["positions"] = {k: v for k, v in pos.items()
                        if isinstance(v, list) and len(v) == 2 and all(isinstance(n, int) for n in v)}
    if not isinstance(cfg["scrap_below"], (int, float)) or not 0 <= cfg["scrap_below"] < 1e6:
        cfg["scrap_below"] = DEFAULTS["scrap_below"]
    if not isinstance(cfg["hide_after"], (int, float)) or not 0 < cfg["hide_after"] <= 60:
        cfg["hide_after"] = DEFAULTS["hide_after"]
    if cfg["close"] not in CLOSE:
        cfg["close"] = DEFAULTS["close"]
    if not link.valid(cfg["code"]):
        cfg["code"], cfg["cloud"] = "", False
    if cfg["discount"] not in DISCOUNTS:
        cfg["discount"] = DEFAULTS["discount"]
    if cfg["status"] not in STATUS.values():
        cfg["status"] = DEFAULTS["status"]
    return cfg


def age(listing):
    s = trade.age_seconds(listing)
    for n, unit in ((86400, "T"), (3600, "Std"), (60, "Min")):
        if s >= n:
            return f"{int(s // n)} {t(unit)}"
    return t("neu")


def clock(s):
    return f"{int(s) // 60}:{int(s) % 60:02d}"


def num(v):
    return decimal(f"{v:.2f}".rstrip("0").rstrip("."))


def compare(near, prices):
    return " " + t("Zum Vergleich: {level} kostet {p}.", level=near[0], p=trade.fmt_ex(near[1], prices)) if near else ""


class App:
    def __init__(self, hotkeys=True):
        self.cfg = load_config()
        i18n.set_language(self.cfg["language"])
        self.q = queue.Queue()
        self.parser = self.client = self.prices = None
        self.job = self.counter = 0     # job: angezeigte Prüfung
        self.timer = None
        self.news = self.news_error = None      # Antwort zur neuesten Version, Meldung
        self.news_busy = ""
        self.link, self.link_ok = None, None     # GeForce Now: Abholer, Verbindung
        self.item = None
        self.history = []            # zuletzt geprüfte Items, neuestes zuerst
        self.root = tk.Tk()
        global FONT
        FONT = win.attach(self.root)
        self.root.report_callback_exception = self._callback_error
        self._style()
        self._main_window()
        self.overlay = Overlay(self)
        self.prices_win = PriceList(self)
        self.placed = False
        self.finder = Finder(self)
        self.last_built = None
        self.tags, self.busy = (Tags(self), Busy(self)) if win.SCREEN else (Absent(), Absent())
        self.ocr = scan.Ocr()
        self.hot = None
        if hotkeys and win.SCREEN:
            self.hot = win.HotkeyThread(self._hotkeys(), lambda: self.post(self._close),
                                        lambda: self.overlay.visible or self.prices_win.visible or self.tags.visible, lambda m: self.post(self.set_status, m, True))
            self.hot.start()
        if win.SCREEN:
            threading.Thread(target=self.ocr.start, daemon=True).start()
        elif hotkeys:
            self.copied = win.Clipboard(time.monotonic())
            self.root.after(CLIP, self._look_at_clipboard)
        threading.Thread(target=self._startup, daemon=True).start()
        self.root.after(30, self._pump)
        self.locked_until = self.scan_no = 0
        self.locked_by_server = True
        self.german_game = self.looking = False
        self.found, self.searching = ([], None, None), ""
        self._tick()
        self._watch()
        if hotkeys:
            self.root.after(3000, self._auto_update)
            self._start_link()

    def _hotkeys(self):
        return [(self.cfg["hotkey"], self._hotkey)]

    def _close(self):
        self.overlay.hide()
        self.prices_win.hide()
        self.tags.hide()

    # ---------- Grundlagen ----------
    def post(self, fn, *a):
        self.q.put((fn, a))

    def _pump(self):
        try:
            while True:
                fn, a = self.q.get_nowait()
                try:
                    fn(*a)
                except Exception as e:
                    self.set_status(t("Interner Fehler: {e}", e=e), True)
        except queue.Empty:
            pass
        self.root.after(30, self._pump)

    def _callback_error(self, typ, exc, tb):
        self.set_status(t("Interner Fehler: {e}", e=exc), True)

    def save(self):
        CONFIG.write_text(json.dumps(self.cfg, indent=2, ensure_ascii=False), "utf8")

    def _style(self):
        s = ttk.Style(self.root)
        s.theme_use("clam")
        s.configure("Vertical.TScrollbar", background=LINE, troughcolor=PANEL, bordercolor=PANEL, lightcolor=LINE, darkcolor=LINE, arrowcolor=GOLD)
        s.map("Vertical.TScrollbar", background=[("disabled", PANEL), ("active", DIM)])
        s.configure("TCombobox", fieldbackground=PANEL, background=LINE, foreground=TEXT, arrowcolor=GOLD,
                    bordercolor=LINE, lightcolor=PANEL, darkcolor=PANEL)
        s.map("TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", TEXT)],
              selectbackground=[("readonly", PANEL)], selectforeground=[("readonly", TEXT)])
        for k, v in (("background", PANEL), ("foreground", TEXT), ("selectBackground", LINE), ("selectForeground", GOLD)):
            self.root.option_add(f"*TCombobox*Listbox.{k}", v)

    def _main_window(self):
        top = self.root
        top.title("LootScale")
        top.configure(bg=BG)
        top.resizable(False, False)
        r = self.main = tk.Frame(top, bg=BG, padx=18, pady=14)        # links daneben steht die Item-Suche
        r.grid(row=0, column=1, sticky="n")
        label(r, "LootScale", GOLD, 15, True).grid(row=0, column=0, columnspan=2, sticky="w")
        self.hint = label(r, "", DIM)
        self.hint.grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 10))
        label(r, t("Liga")).grid(row=2, column=0, sticky="w", pady=3)
        self.league = ttk.Combobox(r, state="readonly", width=30)
        self.league.grid(row=2, column=1, sticky="ew", pady=3)
        self.league.bind("<<ComboboxSelected>>", lambda e: self._league_changed())
        label(r, t("Taste")).grid(row=3, column=0, sticky="w", padx=(0, 14), pady=3)
        self.key = entry(r, 14)
        self.key.insert(0, self.cfg["hotkey"])
        self.key.grid(row=3, column=1, sticky="ew", pady=3)
        for ev in ("<Return>", "<FocusOut>"):
            self.key.bind(ev, lambda _: self._hotkey_changed())
        label(r, t("Sprache")).grid(row=4, column=0, sticky="w", pady=3)
        self.language = ttk.Combobox(r, state="readonly", width=30, values=list(i18n.LANGUAGES))
        self.language.set(next(k for k, v in i18n.LANGUAGES.items() if v == i18n.lang))
        self.language.grid(row=4, column=1, sticky="ew", pady=3)
        self.language.bind("<<ComboboxSelected>>", lambda e: self._language_changed())
        label(r, t("Verschrotten unter (ex)")).grid(row=5, column=0, sticky="w", padx=(0, 14), pady=3)
        self.scrap = entry(r, 14)
        self.scrap.insert(0, num(self.cfg["scrap_below"]))
        self.scrap.grid(row=5, column=1, sticky="ew", pady=3)
        for ev in ("<Return>", "<FocusOut>"):
            self.scrap.bind(ev, lambda _: self._scrap_changed())
        label(r, t("Preisfenster schließen")).grid(row=6, column=0, sticky="nw", padx=(0, 14), pady=5)
        f = tk.Frame(r, bg=BG)
        f.grid(row=6, column=1, sticky="ew", pady=3)
        f.columnconfigure(0, weight=1)
        self.close = ttk.Combobox(f, state="readonly", width=22)
        self.close.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.close.bind("<<ComboboxSelected>>", lambda e: self._close_changed())
        self.close_hint = label(f, "", DIM, 9, wrap=200)
        self.close_hint.grid(row=1, column=0, sticky="w", pady=(3, 0))
        self.hide_after = entry(f, 5)
        self.hide_after.insert(0, num(self.cfg["hide_after"]))
        for ev in ("<Return>", "<FocusOut>"):
            self.hide_after.bind(ev, lambda _: self._hide_changed())
        self._show_close()
        if not win.SCREEN:                          # keine Taste, und das Preisfenster bleibt offen
            for w in r.grid_slaves(row=3) + r.grid_slaves(row=6):
                w.grid_remove()
            self.watch = tk.BooleanVar(value=self.cfg["watch"])
            check(r, t("Kopierte Items automatisch prüfen"), self.watch, self._watch_changed).grid(
                row=3, column=0, columnspan=2, sticky="w", pady=(6, 2))
        self.base_only = tk.BooleanVar(value=self.cfg["base_only"])
        check(r, t("Nur exakt gleiche Basis vergleichen"), self.base_only, self._base_changed).grid(
            row=7, column=0, columnspan=2, sticky="w", pady=(6, 2))
        button(r, t("Letztes Ergebnis zeigen"), self.show_last).grid(
            row=9, column=0, columnspan=2, sticky="ew", pady=(10, 4))
        lists = tk.Frame(r, bg=BG)
        lists.grid(row=10, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        button(lists, t("Preisliste öffnen"), lambda: self.prices_win.browse()).pack(fill="x")
        self.link_box = tk.Frame(r, bg=BG)
        self.link_box.grid(row=11, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        self._show_link()
        self.status = label(r, t("Lade Daten …"), DIM, wrap=330)
        self.status.grid(row=12, column=0, columnspan=2, sticky="w")
        self.quota = label(r, "", DIM, wrap=330)
        self.quota.grid(row=13, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self.news_box = tk.Frame(r, bg=BG)
        self.news_box.grid(row=14, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self._show_update()
        top.protocol("WM_DELETE_WINDOW", self.quit)
        self._hint()

    def _watch_changed(self):
        self.cfg["watch"] = self.watch.get()
        self.save()
        self._hint()

    def _look_at_clipboard(self):
        """Nur Linux: ein im Spiel kopiertes Item gleich prüfen. Anderer Text wird nicht beachtet."""
        self.root.after(CLIP, self._look_at_clipboard)
        text = self.copied.fresh(time.monotonic())
        if text and self.cfg["watch"] and self.parser and link.ITEM.match(text):
            self.check_text(text, None)

    def _hint(self):
        if not win.SCREEN:
            self.hint.config(text=t("Item im Spiel mit Strg+Alt+C kopieren, der Preis erscheint hier.") if self.cfg["watch"] else "")
            return
        self.hint.config(text=t("Im Spiel {key}: Maus auf dem Item oder im Remnant.\nEsc schließt die Anzeige.",
                                key=self.cfg["hotkey"]))

    # ---------- GeForce Now ----------
    def _show_link(self):
        box = self.link_box
        for w in box.winfo_children():
            w.destroy()
        box.columnconfigure(1, weight=1)
        self.cloud = tk.BooleanVar(value=self.cfg["cloud"])
        check(box, t("GeForce Now: Items von der Webseite holen"), self.cloud, self._cloud_changed).grid(
            row=0, column=0, columnspan=3, sticky="w")
        self.link_state = None
        if not self.cfg["cloud"]:
            return
        label(box, t("Code")).grid(row=1, column=0, sticky="w", padx=(24, 8))
        label(box, link.shown(self.cfg["code"]), GOLD, 13, True).grid(row=1, column=1, sticky="w")
        button(box, t("Link kopieren"), self._copy_link).grid(row=1, column=2, sticky="e")
        label(box, t("Den Link in GeForce Now im Browser von Steam öffnen und kopierte Items dort einfügen. Der Preis erscheint hier. "
                     "Die Itemtexte laufen dafür kurz über derdiek.de."), DIM, 9, wrap=305).grid(
            row=2, column=0, columnspan=3, sticky="w", padx=(24, 0), pady=(4, 0))
        self.link_state = label(box, "", DIM, 9, wrap=200)
        self.link_state.grid(row=3, column=0, columnspan=2, sticky="w", padx=(24, 0), pady=(4, 0))
        new = label(box, t("Neuer Code"), DIM, 9, cursor="hand2")
        new.grid(row=3, column=2, sticky="e", pady=(4, 0))
        new.bind("<Button-1>", lambda e: self._new_code())
        self._link_changed(self.link_ok)

    def _link_changed(self, ok):
        self.link_ok = ok
        if self.link_state:
            self.link_state.config(text=t("Verbindung wird aufgebaut …") if ok is None else t("Wartet auf Items …") if ok
                                   else t("derdiek.de ist nicht erreichbar, neuer Versuch folgt."), fg=WARN if ok is False else DIM)

    def _start_link(self):
        if self.link:
            self.link.stop()
        self.link = self.link_ok = None
        if self.cfg["cloud"]:
            me = self.link = link.Link(self.cfg["code"], lambda text: self.post(self._linked, me, text),
                                       lambda ok: self.post(lambda: self.link is me and self._link_changed(ok)))
            me.start()

    def _cloud_changed(self):
        self.cfg["cloud"] = self.cloud.get()
        self.cfg["code"] = self.cfg["code"] or link.new_code()
        self.save()
        self._start_link()
        self._show_link()

    def _new_code(self):
        self.cfg["code"] = link.new_code()
        self.save()
        self._start_link()
        self._show_link()

    def _copy_link(self):
        win.set_clipboard(link.address(self.cfg["code"], i18n.lang))
        self.set_status(t("Link kopiert. In GeForce Now mit Strg+V einfügen."))

    def _linked(self, sender, text):
        """Eingefügtes Item: wie nach dem Tastendruck, nur dass das Spielfenster das vorderste fremde Fenster ist."""
        if sender is not self.link:
            return                                  # inzwischen ausgeschaltet oder neuer Code
        hwnd = win.foreground()
        own = not hwnd or win.is_own(hwnd)
        self.check_text(text, None if own else (win.window_rect(hwnd), win.cursor(), hwnd), True)
        self.overlay.pinned = True                  # hier hält niemand die Taste: offen bis zum Schließen

    # ---------- Version und Updates ----------
    def _show_update(self):
        box, new = self.news_box, self.news and self.news["new"]
        for w in box.winfo_children():
            w.destroy()
        box.columnconfigure(0, weight=1)
        tk.Frame(box, bg=LINE, height=1).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        text, color = t("Version {v}", v=VERSION), DIM
        if new:
            text, color = t("Version {v} ist da (du hast {own})", v=self.news["version"], own=VERSION), GOLD
        elif self.news:
            text += " · " + t("aktuell")
        label(box, text, color, 10, bool(new)).grid(row=1, column=0, sticky="w")
        if self.news_busy:
            self.news_part = label(box, self.news_busy, TEXT)
            self.news_part.grid(row=1, column=1, sticky="e")
        elif not new:
            button(box, t("Nach Updates suchen"), lambda: self.look_for_update(True)).grid(row=1, column=1, sticky="e")
        row = 2
        if new:
            lines = []
            for version, texts in self.news["notes"]:
                if len(self.news["notes"]) > 1:
                    lines.append(version)
                lines += ["• " + x for x in texts[i18n.lang]]
            if lines:
                label(box, "\n".join(lines), TEXT, 9, wrap=330).grid(row=row, column=0, columnspan=2, sticky="w", pady=(4, 0))
                row += 1
            if not self.news_busy:
                text = t("Jetzt aktualisieren") if update.can_replace() else t("Downloadseite öffnen")
                button(box, text, self.start_update).grid(row=row, column=0, columnspan=2, sticky="ew", pady=(6, 0))
                row += 1
        if self.news_error:
            label(box, t(self.news_error), WARN, 9, wrap=330).grid(row=row, column=0, columnspan=2, sticky="w", pady=(4, 0))
            row += 1
            if new and update.can_replace() and not self.news_busy:
                button(box, t("Downloadseite öffnen"), self._download_page).grid(row=row, column=0, columnspan=2, sticky="ew", pady=(4, 0))
                row += 1
        self.auto = tk.BooleanVar(value=self.cfg["updates"])
        check(box, t("Automatisch nach Updates suchen"), self.auto, self._auto_changed, DIM).grid(
            row=row, column=0, columnspan=2, sticky="w", pady=(4, 0))

    def _auto_changed(self):
        self.cfg["updates"] = self.auto.get()
        self.save()

    def _auto_update(self):
        """Nach dem Start und danach einmal am Tag. Installiert wird nur auf Knopfdruck."""
        self.root.after(86_400_000, self._auto_update)
        if self.cfg["updates"]:
            self.look_for_update(False)

    def look_for_update(self, asked):
        if self.news_busy:
            return
        self.news_busy, self.news_error = t("suche …"), None
        self._show_update()

        def work():
            try:
                news, error = update.check(), None
            except Exception:           # kein Netz, Seite nicht erreichbar, unbrauchbare Antwort
                news, error = None, "Die Suche nach Updates hat nicht geklappt. Versuch es später noch einmal."
            self.post(done, news, error)

        def done(news, error):
            self.news_busy, self.news = "", news or self.news
            self.news_error = error if asked else None
            self._show_update()
        threading.Thread(target=work, daemon=True).start()

    def _download_page(self):
        win.open_url(update.SITE + ("price-checker/" if i18n.lang == "de" else "en/price-checker/"))

    def start_update(self):
        if not update.can_replace():
            return self._download_page()
        if self.news_busy:
            return
        self.news_busy, self.news_error, news = t("lade {n} %", n=0), None, self.news
        self._show_update()
        shown = [0]

        def progress(part):
            if (n := int(part * 100)) > shown[0]:
                shown[0] = n
                self.post(lambda: self.news_part.config(text=t("lade {n} %", n=n)))

        def work():
            try:
                data = update.download(news, progress)
                self.post(lambda: self.news_part.config(text=t("starte neu …")))
                update.install(data)
            except Exception as e:
                code = str(e) if isinstance(e, update.UpdateError) else "net"
                return self.post(failed, UPDATE_ERROR.get(code, UPDATE_ERROR["net"]))
            self.post(self.quit)

        def failed(text):
            self.news_busy, self.news_error = "", text
            self._show_update()
        threading.Thread(target=work, daemon=True).start()

    def _language_changed(self):
        """Fenster in der neuen Sprache neu aufbauen. Laufende Ergebnisse verfallen."""
        code = i18n.LANGUAGES[self.language.get()]
        if code == i18n.lang:
            return
        self._close()
        i18n.set_language(code)
        self.cfg["language"] = code
        self.save()
        self.history, self.job = [], 0
        leagues = self.league["values"]
        for w in self.root.winfo_children():
            w.destroy()
        self._main_window()
        self.overlay, self.prices_win, self.finder = Overlay(self), PriceList(self), Finder(self)
        self.league["values"] = leagues
        self.league.set(self.cfg["league"])
        if self.prices:
            self._refresh_prices()

    def set_status(self, text, warn=False):
        self.status.config(text=text, fg=WARN if warn else DIM)

    def _scrap_changed(self):
        try:
            v = float(self.scrap.get().replace(",", "."))
            if not 0 <= v < 1e6:
                raise ValueError
        except ValueError:
            self.set_status(t("Bitte eine Zahl in Exalted eingeben, z. B. 1 oder 0,5. 0 schaltet die Empfehlung ab."), True)
            return
        if v != self.cfg["scrap_below"]:
            self.cfg["scrap_below"] = v
            self.save()
            self.set_status(t("Verschrotten unter {v} ex.", v=num(v)) if v else t("Empfehlung abgeschaltet."))

    def _show_close(self):
        """Auswahl samt Zusatz: Sekunden bei „Nach Zeit“, sonst eine Erklärung."""
        key, mode = win.hold_name(self.cfg["hotkey"]), self.cfg["close"]
        self.close.config(values=[t("Nach Zeit"), t("Beim Loslassen von {key}", key=key), t("Gar nicht")])
        self.close.current(CLOSE.index(mode))
        self.close_hint.config(text={"time": t("Sekunden:"), "never": t("Bleibt offen bis Esc oder ✕."),
                                     "release": t("{key} halten, bis der Preis da ist. Mit der Maus darauf bleibt es offen.", key=key)}[mode])
        if mode == "time":
            self.hide_after.grid(row=1, column=1, sticky="e", pady=(3, 0))
        else:
            self.hide_after.grid_forget()

    def _close_changed(self):
        self.cfg["close"] = CLOSE[self.close.current()]
        self.close.selection_clear()
        self.save()
        self._show_close()

    def _hide_changed(self):
        try:
            v = float(self.hide_after.get().replace(",", "."))
            if not 0 < v <= 60:
                raise ValueError
        except ValueError:
            self.set_status(t("Bitte mehr als 0 und höchstens 60 Sekunden eingeben."), True)
            return
        if v != self.cfg["hide_after"]:
            self.cfg["hide_after"] = v
            self.save()
            self.set_status(t("Fenster schließt nach {v} s, außer die Maus ist darüber.", v=num(v)))

    def _base_changed(self):
        self.cfg["base_only"] = self.base_only.get()
        self.save()

    def _hotkey_changed(self):
        new = self.key.get().strip()
        if new == self.cfg["hotkey"]:
            return
        try:
            win.parse_hotkey(new)
        except ValueError as e:
            self.set_status(t("Hotkey ungültig: {e}. Beispiele: Ctrl+E, Ctrl+Shift+F, F4", e=e), True)
            return
        self.cfg["hotkey"] = new
        self.save()
        self._show_close()
        if self.hot:
            self.hot.set_hotkeys(self._hotkeys())
        self._hint()
        self.set_status(t("Hotkey ist jetzt {key}.", key=new))

    # ---------- Daten ----------
    def _startup(self):
        try:
            leagues = trade.leagues()
            parser = Parser(trade.reference("stats"), trade.reference("items"))
            static = trade.reference("static")
        except Exception as e:
            self.post(self.set_status, t("Start fehlgeschlagen: {e}", e=e), True)
            self.post(lambda: self.root.after(20000, lambda: threading.Thread(target=self._startup, daemon=True).start()))
            return
        self.post(self._ready, leagues, parser, static)

    def _ready(self, leagues, parser, static):
        self.parser, self.static = parser, static
        self.league["values"] = leagues
        if self.cfg["league"] not in leagues:
            self.cfg["league"] = leagues[0]
        self.league.set(self.cfg["league"])
        self._league_changed()

    def _league_changed(self):
        self.cfg["league"] = self.league.get()
        self.save()
        limiter = self.client.limiter if self.client else trade.RateLimiter(DATA)
        self.client = trade.Client(self.cfg["league"], limiter)         # Limits gelten pro IP, nicht pro Liga
        if lock := limiter.locks():              # Sperre aus der letzten Sitzung
            self.locked_until, self.locked_by_server = lock
        self.prices = trade.Prices(self.cfg["league"], self.static)
        self._refresh_prices()

    def _refresh_prices(self):
        """Beim Start, bei Ligawechsel und danach alle 30 Minuten im Hintergrund."""
        if self.timer:
            self.root.after_cancel(self.timer)
        self.timer = self.root.after(trade.Prices.REFRESH * 1000 + 5000, self._refresh_prices)
        prices = self.prices

        def load():
            prices.refresh()
            self.post(self._rates_loaded, prices)
            n = len(prices.data)
            text = (t("Bereit. {n} Kurse geladen um {time}.", n=n, time=f"{datetime.now():%H:%M}") if n > 1
                    else t("Bereit, aber poe.ninja liefert gerade keine Kurse."))
            self.post(lambda: self.set_status(text, n <= 1) if prices is self.prices else None)
        self.set_status(t("Lade Kurse …"))
        threading.Thread(target=load, daemon=True).start()

    def _rates_loaded(self, prices):
        """Ein schon gezeigtes Ergebnis mit den neuen Kursen umrechnen."""
        entry = next((h for h in self.history if h["job"] == self.job), None)
        if entry and entry["kind"] == "result" and entry["prices"] is prices and self.view.visible:
            self.view.show_entry(entry)

    @property
    def view(self):
        """Wo das aktuelle Ergebnis steht: in der Item-Suche, wenn es von dort kommt, sonst im Preisfenster."""
        return self.finder.result if self.item and self.item.built else self.overlay

    # ---------- Ablauf ----------
    def _hotkey(self, hwnd):
        """Läuft im Hotkey-Thread."""
        if win.is_cloud(hwnd):                      # dort lässt sich nichts kopieren, nur das Bild lesen
            self._start_scan(hwnd, None, None, None)
            return
        rect, cur = win.window_rect(hwnd), win.cursor()
        # Kopiert das Spiel nicht gleich, schon parallel die Belohnungen im Bild lesen. Kommt doch ein Item, zählt das.
        decided, is_item, rewards = (threading.Event() for _ in range(3))
        text = win.copy_item(on_slow=lambda: self._start_scan(hwnd, decided, is_item, rewards), stop=rewards,
                             log=self.client.limiter.log if self.client else lambda s: None)
        if text:
            is_item.set()
            self.post(self.busy.hide)
            self.post(self.check_text, text, (rect, cur, hwnd))
        decided.set()

    def _start_scan(self, hwnd, decided, is_item, rewards):
        """Läuft im Hotkey-Thread: erst eigene Fenster ausblenden, dann Bildschirm lesen."""
        rect, cur = win.window_rect(hwnd), win.cursor()
        gone = threading.Event()
        self.post(lambda: (self._close(), self.busy.show(cur), self.root.update_idletasks(), gone.set()))
        threading.Thread(target=self._scan, args=(hwnd, rect, cur, gone, decided, is_item, rewards), daemon=True).start()

    def _scan(self, hwnd, rect, cur, gone, decided=None, is_item=None, rewards=None):
        gone.wait(1)
        time.sleep(0.06)
        try:
            lines, prices = self.ocr.read(*rect, 1.0), self.prices          # erst schnell: reicht für das Exchange-Fenster
            if not prices:
                raise scan.ScanError(t("Kurse werden noch geladen."))
            self.post(self.busy.step, 0.5)
            gems = self.parser.gems
            gem = None
            for fine in (False, True):
                if fine:
                    lines = self.ocr.read(0, 0, rect[2] - rect[0], rect[3] - rect[1], 1.6, True)
                    self.post(self.busy.step, 0.8)
                spots, pitch, none = scan.read_exchange(self.ocr, rect, lines, prices.ids, self.parser.german.items) if isinstance(lines, scan.Lines) else ([], 0, set())
                if spots:                           # Currency Exchange: Preise direkt an die Items schreiben
                    if rewards:
                        rewards.set()
                    if decided and decided.wait(3) and is_item.is_set():
                        return
                    self.post(self.busy.step, 0.9)
                    if not prices.ready(12):
                        raise scan.ScanError(t("Kurse werden noch geladen."))
                    self.post(self.tags.show, spots, pitch, prices, rect, hwnd, none)
                    return
            if isinstance(lines, scan.Lines):
                gem = scan.hovered_gem(lines, (cur[0] - rect[0], cur[1] - rect[1]), gems, self.parser.german.items)
            hits, local = (scan.find_items(lines, prices.ids, g, gems) for g in (None, self.parser.german.items))
            if rewards and (local or gem):
                rewards.set()                       # Belohnungen gefunden: nicht länger auf ein Item warten
            if decided and decided.wait(3) and is_item.is_set():
                return
            if gem and gem[1]:                      # Fenster der Gemme ist offen: genau sie mit diesem Level suchen
                self.post(self.check_gem, *gem, (rect, cur, hwnd))
                return
            prices.ready(12)
            if len(local) != len(hits):
                self.german_game = len(local) > len(hits)
            found = [(n, q, prices.lookup(n)[1] or (prices.last(n) or (0, None))[1]) for n, q in local]
            self.scan_no += 1
            self.found = found, prices, (rect, cur, hwnd)
            self.looking, self.searching = bool(self.unpriced()), ""
            shown = threading.Event()
            self.post(lambda f=self.found: (self.busy.hide(), self.prices_win.show_scan(*f), shown.set()))
            shown.wait(3)
            self._offers(self.scan_no, False, gem and gem[0])
        except Exception as e:
            self.post(self.set_status, t("Scan fehlgeschlagen: {e}", e=e), True)
            self.post(self.prices_win.show_scan, None, self.prices, (rect, cur, hwnd), str(e))
        finally:
            self.post(self.busy.hide)

    def _aged(self):
        """Belohnungen des letzten Scans, die weder Kurs noch aktuellen Marktpreis haben -> [(Name, alter Preis)]"""
        found, prices, _ = self.found
        names = dict.fromkeys(n for n, _, _ in found if not prices.lookup(n)[1] and not prices.offer(n))
        return [(n, (prices.last(n) or (0, None))[1]) for n in names]

    def unpriced(self):
        """Davon die, die sich zu suchen lohnt."""
        return [n for n, v in self._aged() if v is None or v > self.cfg["scrap_below"]]

    def cheap(self):
        """Davon die, die zuletzt höchstens die Verschrottungsgrenze wert waren. Neue Suche nur auf Knopfdruck."""
        return [n for n, v in self._aged() if v is not None and v <= self.cfg["scrap_below"]]

    def _offers(self, no, forced, first=None):
        """Marktpreise für Belohnungen ohne Kurs nachladen, solange die Liste offen ist. Ohne forced bleiben
        ein paar Prüfungen für Items übrig, denn jede Belohnung kostet eine."""
        note = ""

        def show():
            if no == self.scan_no:
                self.post(lambda f=self.found, n=note: self.prices_win.show_scan(*f, "", n) if self.prices_win.visible else None)
        active = lambda: no == self.scan_no and self.prices_win.visible
        try:
            for name in sorted(self.unpriced() + (self.cheap() if forced else []), key=lambda n: n != first):      # die unter der Maus zuerst
                if not forced and self.client.limiter.left()[0] <= RESERVE:
                    note = t("Angehalten, damit noch Prüfungen für Items frei bleiben.")
                    break
                wait = self.client.limiter.wait_time("search")
                if wait > PAUSE:
                    note = str(trade.RateLimited(wait))
                    break
                # Hier warten statt in der Suche, sonst müsste ein Item so lange mitwarten.
                note = t("Kurze Pause wegen des Anfragelimits, geht gleich weiter.") if wait > 1 else ""
                self.searching = name
                show()
                end = time.monotonic() + wait
                while active() and time.monotonic() < end:
                    time.sleep(0.05)
                if not active():
                    break
                note = ""
                try:
                    value = self.client.market_price(name, self.found[1])
                except trade.TradeError as e:
                    note = str(e)
                    break
                if no != self.scan_no:
                    break
                found, prices, place = self.found
                self.found = [(n, q, value if n == name else v) for n, q, v in found], prices, place
        finally:
            if no == self.scan_no:
                self.looking, self.searching = False, ""
                show()

    def more_offers(self):
        if self.looking:
            return
        self.looking = True
        self.prices_win.show_more()
        threading.Thread(target=self._offers, args=(self.scan_no, True), daemon=True).start()

    def local_name(self, name):
        """Währungsname in der Sprache, in der das Spiel läuft."""
        return self.parser.german.name(name) if self.german_game and self.parser else name

    def check_gem(self, name, level, place):
        """Gemme aus der Belohnungsliste mit dem Level aus ihrem Fenster prüfen."""
        self.item = self.parser.parse(f"Item Class: Skill Gems\nRarity: Gem\n{name}\n--------\nLevel: {level}")
        if self.german_game:
            self.item.shown_name = self.item.shown_base = self.local_name(name)
        self.prices_win.hide()
        self.view.show_item(self.item, place)
        self.search()

    def check_text(self, text, place, by_hand=False):
        """by_hand: selbst kopiert, nicht über die Taste. Ohne place ist es das immer."""
        if not self.parser:
            self.set_status(t("Daten werden noch geladen, bitte gleich noch einmal."), True)
            return
        try:
            self.item = self.parser.parse(text)
        except ParseError as e:
            self.set_status(str(e), True)
            if place:
                self.overlay.hide()
                self.prices_win.show_scan(None, self.prices, place, str(e))
            return
        self.german_game = is_german(text)
        self.item.plain = (by_hand or not place) and any(m.ids for m in self.item.mods) and not DETAILS.search(text)
        if place:
            self.prices_win.hide()
        self.view.show_item(self.item, place)
        self.search()

    def search(self, exact=False):
        self.counter += 1
        self.job = self.counter
        entry = {"item": self.item, "kind": "busy", "data": t("Suche …"), "prices": self.prices, "job": self.job,
                 "start": time.monotonic()}
        self.history = [entry] + [h for h in self.history if h["item"].raw != self.item.raw][:HISTORY]
        self.view.show_entry(entry)
        opts = {k: self.cfg[k] for k in ("status", "base_only")} | {"exact": exact}
        threading.Thread(target=self._work, daemon=True, args=(entry, self.cfg["discount"] / 100, opts, self.client)).start()

    def _work(self, entry, discount, opts, client):
        """Läuft auch weiter, wenn inzwischen das nächste Item geprüft wird. Das Ergebnis landet dann in der Liste."""
        item, prices = entry["item"], entry["prices"]

        def done(kind, data):
            self.post(self._update, entry, kind, data)
        try:
            # Ausrüstung braucht die Kurse nur zum Umrechnen, die Suche soll nicht an poe.ninja hängen.
            gear = item.category or item.gem_level
            prices.ready(2 if gear else 12)
            if not gear:
                cid, value = prices.lookup(item.base)
                if value:
                    done("currency", value)
                    return
                r = client.check(item, discount, opts, lambda s: done("busy", s))
                if cid and not r["listings"]:
                    near = prices.similar(item.base)
                    raise trade.TradeError(t("Weder Kurs noch Marktangebote gefunden.") + compare(near, prices))
                done("result", r)
                return
            done("result", client.check(item, discount, opts, lambda s: done("busy", s), prices))
        except trade.RateLimited as e:
            done("limit", e)
        except trade.TradeError as e:
            done("error", str(e))
        except Exception as e:
            done("error", t("Unerwarteter Fehler: {e}", e=f"{type(e).__name__}: {e}"))

    def _remember(self, item, data):
        """Item-Suche: Preis der vorigen Suche zum selben Item dazulegen, damit man sieht, was eine Änderung ausmacht."""
        s = trade.summarize(data["listings"], self.prices)
        now = {(m.shown or t(m.text), m.manual) for m in item.mods if m.enabled}
        old = self.last_built
        if old and old[0] == (item.title, item.base) and old[1] != now and s:
            names = lambda a, b: [x for x, _ in sorted(a - b, key=str)]
            data["before"] = old[2], names(old[1], now), names(now, old[1])
        if s and not data["relaxed"]:
            self.last_built = (item.title, item.base), now, trade.fmt_price(s["min"]["amount"], s["min"]["currency"])

    def compare_mods(self, entry):
        """Dieselbe Suche je einmal ohne einen der Werte: Welcher macht das Item teuer?"""
        r, item, client, prices = entry["data"], entry["item"], self.client, entry["prices"]
        mods = [m for m in item.mods if m.enabled]
        self._compare(entry, "without", [(m, [x for x in mods if x is not m]) for m in self.comparable(mods)])

    @staticmethod
    def comparable(mods):
        """„Rüstung ab 1“ legt nur die Art fest und kostet nichts, dafür lohnt keine Suche."""
        return [m for m in mods if m.kind != "prop" or m.manual > 1]

    def compare_tiers(self, entry, m):
        """Dieselbe Suche mit niedrigeren Stufen des teuersten Modifiers."""
        mods, jobs = [x for x in entry["item"].mods if x.enabled], []
        for step in m.steps:
            low = copy.copy(m)
            low.manual = step[1]
            jobs.append((step, [low if x is m else x for x in mods]))
        entry["data"]["tier_of"] = m
        self._compare(entry, "tiers", jobs)

    def _compare(self, entry, what, jobs):
        entry["data"][what] = {"rows": [], "left": len(jobs), "note": ""}
        self.view.show_without(entry)
        threading.Thread(target=self._run_compare, args=(entry, what, jobs, self.client, self.cfg["status"]), daemon=True).start()

    def _run_compare(self, entry, what, jobs, client, status):
        note = ""
        for key, mods in jobs:
            try:
                if client.limiter.left()[0] <= SPARE:
                    note = t("Hier gestoppt, damit noch Prüfungen für deine Items übrig bleiben.")
                    break
                total, found = client.cheapest(entry["item"], mods, status)
            except trade.TradeError as e:           # auch Sperren
                note = t("Abgebrochen: {e}", e=e)
                break
            except Exception as e:
                note = t("Abgebrochen: {e}", e=f"{type(e).__name__}: {e}")
                break
            s = trade.summarize(found, entry["prices"])
            self.post(self._compared, entry, what, (key, total, s and trade.fmt_price(s["min"]["amount"], s["min"]["currency"]), s and s["min_ex"]))
        self.post(self._compared, entry, what, None, note)

    def _compared(self, entry, what, row, note=""):
        w = entry["data"][what]
        if row:
            w["rows"].append(row)
            w["left"] -= 1
        else:
            w["left"], w["note"] = 0, note
        self.show_quota()
        if entry["job"] == self.job:
            self.view.show_without(entry)

    def _update(self, entry, kind, data):
        entry["kind"], entry["data"] = kind, data
        if kind == "result" and "used" in data:     # Haken zeigen, wonach wirklich gesucht wurde
            used = {id(m) for m in data["used"]}
            for m in entry["item"].mods:
                m.dropped = m.dropped or m.enabled and id(m) not in used
                m.enabled = id(m) in used
            if entry["item"].built:
                self._remember(entry["item"], data)
        if kind == "limit":
            if data.until > self.locked_until:
                self.locked_until, self.locked_by_server = data.until, data.server
        elif kind != "busy" and not self.locked_until and (lock := self.client.limiter.locks()):
            self.locked_until, self.locked_by_server = lock         # Versuch ohne Antwort: Sperre gilt weiter
        elif kind == "result" and not self.locked_until and self.status.cget("fg") == WARN:
            self.set_status(t("Bereit, die Trade-Seite ist wieder frei."))
        if not any(h is entry for h in self.history):
            return                                  # Sprache gewechselt oder Liste geleert
        if entry["job"] == self.job:
            self.view.since = None               # Zeit zählt ab dem neuen Stand
            self.view.show_entry(entry)
            self.show_quota()
        elif kind != "busy":
            self.view.show_history()

    def retry(self):
        """Knopf bei einer Sperre: ein Versuch vor Ablauf der angekündigten Zeit."""
        left = self.client.limiter.allow_probe()
        if left:
            self.view.info.config(text=t("Nächster Versuch in {t} möglich.", t=clock(left + 1)), fg=WARN)
            return
        self.locked_until = 0
        self.search()

    def show_quota(self):
        """Wie viele Prüfungen noch gehen. Im Preisfenster nur, wenn eine Pause bevorsteht."""
        if not self.client:
            return                                  # Start: Daten werden noch geladen
        n, pause = self.client.limiter.left()
        if self.locked_until or self.client.limiter.locks():
            text = ""
        elif n:
            text = (t("Noch etwa 1 Prüfung frei, danach Pause ({t}).", t=clock(pause + 1)) if n == 1 else
                    t("Noch etwa {n} Prüfungen frei, danach Pause ({t}).", n=n, t=clock(pause + 1)) if n <= FEW else
                    t("Noch etwa {n} Prüfungen frei.", n=n))
        else:
            text = t("Keine Prüfung mehr frei, weiter in {t}.", t=clock(pause + 1))
        self.quota.config(text=text, fg=WARN if n <= FEW else DIM)
        self.view.show_quota(text if n <= FEW else "")

    def _tick(self):
        """Countdown einer Sperre. Danach wird das angezeigte Item automatisch erneut gesucht."""
        self.root.after(1000, self._tick)
        now = next((h for h in self.history if h["job"] == self.job and h["kind"] == "busy"), None)
        if now and time.monotonic() - now["start"] > 6 and self.view.visible:
            self.view.info.config(text=t("{what} Dauert schon {n} s.", what=now["data"], n=int(time.monotonic() - now["start"])))
        self.show_quota()
        if not self.locked_until:
            return
        left = self.locked_until - time.time()
        shown = next((h for h in self.history if h["job"] == self.job and h["kind"] == "limit"), None)
        if left > 0:
            self.set_status((t("Trade-Seite gesperrt, frei in {t}. Kurse und Scan gehen weiter.", t=clock(left)) if self.locked_by_server
                             else t("Vorsorgliche Pause, weiter in {t}. Kurse und Scan gehen weiter.", t=clock(left))), True)
            if shown:
                self.view.update_limit(left)
            return
        self.locked_until = 0
        self.set_status(t("Bereit, die Trade-Seite ist wieder frei."))
        if shown and self.view.visible:
            self.search()

    def _watch(self):
        """Ohne Maus darüber und ohne gehaltene Zusatztaste (Strg bei Ctrl+E) je nach Einstellung schließen."""
        self.root.after(60, self._watch)
        mode, now = self.cfg["close"], time.monotonic()
        after = {"time": self.cfg["hide_after"], "release": GRACE, "never": None}[mode]
        held = win.modifier_down(self.cfg["hotkey"])
        for w in (self.overlay, self.prices_win):
            if not w.visible:
                continue
            busy = held or w.in_use() or w.hovered() or win.mouse_down() and w.alpha == 1
            if busy or mode != "release":                   # beim Loslassen gleich zu, ohne vorher zu verblassen
                w.fade(1 if busy else FADED)
            if busy or after is None or mode == "time" and w.loading():
                w.since = None
            elif w.since is None:
                w.since = now
            elif now - w.since >= after:
                w.hide()

    def menu_open(self):
        return bool(self.root.tk.call("grab", "current"))

    def typing(self, w):
        """Schreibmarke steht in einem Feld dieses Fensters, und es ist im Vordergrund."""
        if win.foreground() != win.toplevel_hwnd(w.winfo_id()):
            return False
        try:
            f = self.root.focus_get()
            return f is not None and f.winfo_class() == "Entry" and f.winfo_toplevel() == w      # nicht TCombobox
        except KeyError:                            # Fokus in der Liste eines Auswahlmenüs
            return True

    def recall(self, entry):
        """Früheres Ergebnis aus der Liste wieder anzeigen."""
        self.item, self.job = entry["item"], entry["job"]
        self.view.show_item(self.item, None, keep=True)
        if entry["kind"] == "limit" and entry["data"].until <= time.time():
            self.search()
        else:
            self.view.show_entry(entry)

    def show_last(self):
        """Ausgeblendetes Ergebnis wieder zeigen, samt Liste der zuletzt geprüften Items."""
        entry = next((h for h in self.history if h["job"] == self.job), None)
        if not entry:
            self.set_status(t("Noch kein Item geprüft."))
            return
        self.item = entry["item"]
        self.view.show_item(self.item, None)
        self.view.show_entry(entry)

    def clear_history(self):
        self.history = self.history[:1]
        self.overlay.show_history()

    def quit(self):
        if self.link:
            self.link.stop()
        r = self.root
        if r.state() == "normal":
            self.cfg["positions"]["window"] = [r.winfo_x(), r.winfo_y()]
            self.save()
        r.destroy()

    def run(self):
        self.root.mainloop()
        if self.hot:
            self.hot.running = False
            self.hot.join(1)
        self.ocr.stop()


def label(parent, text="", fg=TEXT, size=10, bold=False, wrap=0, **k):
    return tk.Label(parent, text=text, fg=fg, bg=k.pop("bg", parent["bg"]), font=(FONT, size, "bold" if bold else "normal"),
                    justify="left", anchor="w", wraplength=wrap, **k)


def entry(parent, width):
    return tk.Entry(parent, width=width, bg=PANEL, fg=TEXT, insertbackground=GOLD, relief="flat", font=(FONT, 10),
                    highlightthickness=1, highlightbackground=LINE, highlightcolor=GOLD, disabledbackground=BG)


def button(parent, text, cmd):
    return tk.Button(parent, text=text, command=cmd, bg=LINE, fg=GOLD, activebackground=GOLD, activeforeground=BG,
                     relief="flat", bd=0, padx=12, pady=5, font=(FONT, 10), cursor="hand2",
                     **({} if win.SCREEN else {"highlightthickness": 0}))      # unter Linux sonst mit hellem Rand


def check(parent, text, var, cmd=None, fg=TEXT):
    return tk.Checkbutton(parent, text=text, variable=var, command=cmd, bg=parent["bg"], fg=fg, selectcolor=PANEL,
                          activebackground=parent["bg"], activeforeground=GOLD, bd=0, highlightthickness=0,
                          font=(FONT, 10), anchor="w", justify="left")


class Absent:
    """Steht für Fenster, die es nur mit Bildschirm-Lesen gibt."""
    visible = False

    def hide(self):
        pass


class Movable:
    """Fenster am Titel verschieben. Die Position wird gemerkt, Doppelklick stellt die Automatik wieder her."""
    pos_key = ""
    since = None                            # seit wann das Ergebnis ohne Maus darüber dasteht
    alpha = 1

    def fade(self, alpha):
        if alpha != self.alpha:
            self.alpha = alpha
            self.win.attributes("-alpha", alpha)
            self.keep_game_active()                 # Tk setzt den Fensterstil dabei neu

    def keep_game_active(self):
        win.click_without_focus(win.toplevel_hwnd(self.win.winfo_id()))

    def hovered(self):
        x, y = win.cursor()
        l, top, r, bottom = win.window_rect(win.toplevel_hwnd(self.win.winfo_id()))
        return l <= x < r and top <= y < bottom

    def loading(self):
        return False

    def movable(self, *widgets):
        self._moved = False
        for x in widgets:
            x.config(cursor="fleur")
            x.bind("<ButtonPress-1>", self._drag_start, add="+")
            x.bind("<B1-Motion>", self._drag)
            x.bind("<ButtonRelease-1>", self._drag_end)
            x.bind("<Double-Button-1>", self._reset_pos)

    def _drag_start(self, e):
        self._moved = False
        self._off = e.x_root - self.win.winfo_x(), e.y_root - self.win.winfo_y()

    def _drag(self, e):
        self._moved = True
        self.win.geometry(f"+{e.x_root - self._off[0]}+{e.y_root - self._off[1]}")

    def _drag_end(self, e):
        if self._moved:
            self._moved = False
            self.app.cfg["positions"][self.pos_key] = [e.x_root - self._off[0], e.y_root - self._off[1]]
            self.app.save()

    def _reset_pos(self, e):
        if self.app.cfg["positions"].pop(self.pos_key, None):
            self.app.save()

    def saved_pos(self):
        p = self.app.cfg["positions"].get(self.pos_key)
        return p if p and win.on_screen(p[0] + 60, p[1] + 20) else None      # Monitor könnte fehlen


class Tooltip:
    """Werte eines Angebots oder eines geprüften Items, neben dem Overlay. Nimmt nie den Fokus."""
    WRAP = 300
    MARK = {"ok": ("✓", GREEN), "low": ("↓", WARN), "missing": ("✕", SCRAP)}

    def __init__(self, app, owner):
        self.app, self.owner, self.timer, self.visible = app, owner, None, False
        w = self.win = tk.Toplevel(app.root, bg=LINE)
        w.withdraw()
        w.overrideredirect(True)
        w.attributes("-topmost", True, "-alpha", 0.98)
        w.update_idletasks()
        win.never_activate(win.toplevel_hwnd(w.winfo_id()))
        self.body = tk.Frame(w, bg=BG, padx=12, pady=9)
        self.body.pack(padx=1, pady=1)

    def bind(self, widgets, fill):
        for x in widgets:
            x.bind("<Enter>", lambda e: self.show(e.widget, fill))
            x.bind("<Leave>", lambda e: self._later())

    def _later(self):
        """Kurz warten, damit der Tooltip zwischen den Spalten einer Zeile nicht flackert."""
        self._cancel()
        self.timer = self.win.after(90, self.hide)

    def _cancel(self):
        if self.timer:
            self.win.after_cancel(self.timer)
            self.timer = None

    def hide(self):
        self._cancel()
        if self.visible:
            self.visible = False
            self.win.withdraw()

    def show(self, widget, fill):
        self._cancel()
        for c in self.body.winfo_children():
            c.destroy()
        fill(self)
        self.win.update_idletasks()
        w, h = self.win.winfo_reqwidth(), self.win.winfo_reqheight()
        o = self.owner.win.winfo_toplevel()
        ox, ow = o.winfo_x(), o.winfo_width()
        l, top, r, bottom = win.monitor_rect(ox + ow // 2, widget.winfo_rooty())
        x = ox - w - 6 if ox - l > r - ox - ow else ox + ow + 6         # auf der Seite mit mehr Platz
        x = max(l, min(x, r - w))
        y = max(top + 4, min(widget.winfo_rooty() - 12, bottom - h - 4))
        self.win.geometry(f"+{x}+{y}")
        if not self.visible:
            before = win.foreground()
            self.visible = True
            self.win.deiconify()
            self.win.update_idletasks()
            if before and win.foreground() != before:
                win.focus(before)
        self.win.lift()

    # ---------- Inhalt ----------
    def _head(self, title, color, bits):
        label(self.body, title, color, 11, True, wrap=self.WRAP + 110).pack(anchor="w")
        label(self.body, "  ·  ".join(filter(None, bits)), DIM, 9, wrap=self.WRAP + 110).pack(anchor="w")

    def _grid(self):
        g = tk.Frame(self.body, bg=BG)
        g.pack(fill="x", pady=(7, 0))
        g.columnconfigure(1, weight=1)
        return g

    def listing(self, l, wanted):
        """Angebot im Vergleich mit dem eigenen Item."""
        raw = l["item"]
        rows, other = cmp.compare(wanted, raw, self.app.parser.stats)
        level, quality = cmp.prop_text(raw, "Level"), cmp.prop_text(raw, "Quality")
        self._head(raw.get("name") or raw.get("typeLine", ""), RARITY.get(raw.get("rarity"), GOLD), [
            raw.get("typeLine") if raw.get("name") else "", f"ilvl {raw['ilvl']}" if raw.get("ilvl") else "",
            f"Level {level}" if level else "", t("Qualität {q} %", q=quality.strip("+%")) if quality else "",
            "Corrupted" if raw.get("corrupted") else "", trade.fmt_price(l["amount"], l["currency"])])
        if rows:
            ok = sum(r["state"] == "ok" for r in rows)
            label(self.body, t("{a} von {b} gesuchten Werten passen", a=ok, b=len(rows)), GREEN if ok == len(rows) else GOLD,
                  9, True).pack(anchor="w", pady=(6, 0))
            g = self._grid()
            for c, text in ((2, t("Angebot")), (3, t("Dein Item"))):
                label(g, text, DIM, 8).grid(row=0, column=c, sticky="e", padx=(10, 0))
            for i, r in enumerate(rows, 1):
                mark, color = self.MARK[r["state"]]
                text = t(r["text"]) if r["kind"] in ("prop", "pseudo") else "\n".join(x.replace("\n", " / ") for x in r["parts"] or [r["text"]])
                label(g, mark, color, 9, True).grid(row=i, column=0, sticky="nw", padx=(0, 5))
                label(g, text, DIM if r["state"] == "missing" else TEXT, 9, wrap=self.WRAP).grid(row=i, column=1, sticky="w")
                value = t("fehlt") if r["state"] == "missing" else "" if r["value"] is None else num(r["value"])
                label(g, value, color, 9, True).grid(row=i, column=2, sticky="ne", padx=(10, 0))
                label(g, "" if r["own"] is None else num(r["own"]), DIM, 9).grid(row=i, column=3, sticky="ne", padx=(10, 0))
        shown = {r["text"] for r in rows}
        other = [f"{t(PROP_LABEL[k])}: {num(v)}" for k, v in cmp.properties(raw).items() if PROP_LABEL[k] not in shown] + other
        if other:
            label(self.body, t("Weitere Werte"), DIM, 8).pack(anchor="w", pady=(7, 0))
            for text in other:
                label(self.body, text.replace("\n", " / "), DIM, 9, wrap=self.WRAP + 110).pack(anchor="w")

    def own(self, item):
        """Eigenes, schon geprüftes Item."""
        self._head(item.title, RARITY.get(item.rarity, GOLD), item_bits(item))
        if not item.mods:
            return
        g = self._grid()
        for i, m in enumerate(item.mods):
            text = (f"{t(m.text)}: {num(m.value)}" if m.kind in ("prop", "pseudo") else m.shown or m.text).replace("\n", " / ")
            label(g, "●" if m.enabled else "", GOLD, 8).grid(row=i, column=0, sticky="nw", padx=(0, 5))
            label(g, text, TEXT if m.enabled else DIM, 9, wrap=self.WRAP + 90).grid(row=i, column=1, sticky="w")
        label(self.body, t("● = danach wird gesucht"), DIM, 8).pack(anchor="w", pady=(6, 0))


def item_bits(item):
    return [item.base_title if item.name and item.base_title != item.title else "", item.rarity,
            f"ilvl {item.ilvl}" if item.ilvl else "", f"Level {item.gem_level}" if item.gem_level else "",
            t("Qualität {q} %", q=item.quality) if item.quality else "", "Corrupted" if item.corrupted else "",
            "Mirrored" if item.mirrored else "", t("nicht identifiziert") if item.unidentified else ""]


class Overlay(Movable):
    pos_key = "overlay"

    def __init__(self, app):
        self.app = app
        self.visible = self.pinned = False
        self.game = None
        self.url = None
        self.rows = []
        self._window()
        head = tk.Frame(self.body, bg=BG)
        head.pack(fill="x")
        close = label(head, "✕", DIM, 12, cursor="hand2")
        close.pack(side="right", anchor="n")
        close.bind("<ButtonRelease-1>", lambda e: self.hide())
        self.title = label(head, "", GOLD, 14, True, wrap=WIDTH - 70)
        self.title.pack(anchor="w")
        self.sub = label(head, "", DIM, 9, wrap=WIDTH - 70)
        self.sub.pack(anchor="w")
        self.movable(head, self.title, self.sub)

        price = tk.Frame(self.body, bg=PANEL, padx=12, pady=8)
        price.pack(fill="x", pady=(8, 0))
        self.verdict = label(price, "", GOLD, 13, True)
        self.price = label(price, "", GOLD, 20, True, wrap=WIDTH - 60)
        self.price.pack(anchor="w")
        self.range = label(price, "", TEXT, 11, wrap=WIDTH - 60)
        self.range.pack(anchor="w")
        self.sure = label(price, "", DIM, 9, wrap=WIDTH - 60)
        self.info = label(price, "", DIM, 9, wrap=WIDTH - 60)
        self.info.pack(anchor="w")

        self.list = tk.Frame(self.inner, bg=BG)
        self.list.pack(fill="x", pady=(8, 0))
        self.mods = tk.Frame(self.inner, bg=BG)
        self.mods.pack(fill="x", pady=(8, 0))

        self.parts = tk.Frame(self.inner, bg=PANEL, padx=10, pady=7)
        self.hist = tk.Frame(self.body, bg=BG)
        self.tip = Tooltip(app, self)
        self.quota = label(self.body, "", WARN, 9, wrap=WIDTH - 40)

        foot = self.foot = tk.Frame(self.body, bg=BG)
        foot.pack(fill="x", pady=(10, 0))
        self.discount_label = label(foot, t("Abschlag"), DIM, 9)
        self.discount_label.pack(side="left")
        self.discount = ttk.Combobox(foot, state="readonly", width=5, values=[f"{d} %" for d in DISCOUNTS])
        self.discount.set(f"{app.cfg['discount']} %")
        self.discount.pack(side="left", padx=(5, 8))
        self.discount.bind("<<ComboboxSelected>>", lambda e: self._discount_changed())
        self.status = ttk.Combobox(foot, state="readonly", width=19, values=[t(k) for k in STATUS])
        self.status.current(list(STATUS.values()).index(app.cfg["status"]))
        self.status.pack(side="left")
        self.status.bind("<<ComboboxSelected>>", lambda e: self._status_changed())
        for box in (self.discount, self.status):    # das Auswahlmenü braucht den Fokus, bevor es aufklappt
            box.bind("<ButtonPress-1>", lambda e: self.win.focus_force())
        button(foot, t("Suchen"), self._search).pack(side="right")
        self.web = button(foot, "Web", lambda: self.url and win.open_url(self.url))
        self.web.pack(side="right", padx=6)

    # ---------- Fenster ----------
    def _window(self):
        w = self.win = tk.Toplevel(self.app.root, bg=GOLD)
        w.withdraw()
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.bind("<Escape>", lambda e: self.hide())
        w.bind("<Button-1>", self._click)
        self.body = self.inner = tk.Frame(w, bg=BG, padx=14, pady=10)
        self.body.pack(fill="both", expand=True, padx=1, pady=1)

    def _click(self, e):
        """Den Fokus nur zum Tippen nehmen. Sonst bleibt das Spiel vorn, im Vollbild würde es umspringen."""
        if isinstance(e.widget, tk.Entry) or self.game is None and e.widget.winfo_class() not in ("TCombobox", "Listbox"):
            self.win.focus_force()
        if isinstance(e.widget, tk.Entry):
            e.widget.focus_set()

    def hide(self):
        if not self.visible:
            return
        self.visible = False
        self.tip.hide()
        had_focus = win.foreground() == win.toplevel_hwnd(self.win.winfo_id())
        self.win.withdraw()
        if had_focus and self.game:
            win.focus(self.game)

    def in_use(self):
        """Voll sichtbar und offen lassen: von Hand geöffnet, Menü offen, Eingabe in ein Feld."""
        return self.pinned or self.game is None or self.app.menu_open() or self.app.typing(self.win)

    def loading(self):
        return any(h["job"] == self.app.job and h["kind"] == "busy" for h in self.app.history)

    def _place(self, place):
        self.win.update_idletasks()
        h = self.win.winfo_reqheight()
        if place:
            (l, top, r, bottom), (cx, _), self.game = place
            panel = int((bottom - top) * 0.6165)           # Breite von Inventar bzw. Truhe hängt an der Bildhöhe
            x = r - panel - WIDTH - 8 if cx > (l + r) / 2 else l + panel + 8
            x = max(l, min(x, r - WIDTH))
            y = top + int((bottom - top) * 0.08)
            self.area = (top, bottom)
        else:
            self.game = None
            x, y = self.app.root.winfo_rootx() + 380, max(20, self.app.root.winfo_rooty() - 100)
            self.area = (0, self.win.winfo_screenheight())
        if p := self.saved_pos():
            x, y = p
            self.area = win.monitor_area(x + 60, y + 20)
        self.pos = x, y
        self._fit(h)

    def _fit(self, h=None):
        """Höhe an den Inhalt anpassen, ohne unten aus dem Bild zu laufen."""
        self.win.update_idletasks()
        h = self.win.winfo_reqheight()
        x, y = (self.win.winfo_x(), self.win.winfo_y()) if self.visible else self.pos
        top, bottom = self.area
        self.win.geometry(f"{WIDTH}x{h}+{x}+{max(top, min(y, bottom - h - 10))}")

    # ---------- Inhalt ----------
    def _show_sure(self, level, why=()):
        text, color = SURE[level]
        self.sure.config(text="● " + t("Sicherheit {level}", level=t(text)) + (f": {', '.join(why)}" if why else ""), fg=color)
        self.sure.pack(anchor="w", before=self.info)

    def _verdict(self, r, s):
        limit = not self.item.built and self.app.cfg["scrap_below"]
        return VERDICT.get(trade.verdict(s, r["relaxed"], limit)) if limit else None

    def show_item(self, item, place, keep=False):
        self.item = item
        self.title.config(text=item.title, fg=RARITY.get(item.rarity, GOLD))
        self.sub.config(text="  ·  ".join(filter(None, item_bits(item))))
        self._fill_mods()
        self.foot.pack(fill="x", pady=(10, 0))
        self.show_history()                         # hält die Reihenfolge: Liste unter den Knöpfen
        if keep:
            self._fit()
            return
        self.visible = self.pinned = False
        self.since = None
        self.fade(1 if not place or win.modifier_down(self.app.cfg["hotkey"]) else FADED)
        self._place(place)
        self.win.deiconify()
        self.win.lift()
        self.visible = True
        self.keep_game_active()
        if self.game and win.foreground() != self.game:
            win.focus(self.game)                    # Overlay darf dem Spiel nicht den Fokus nehmen

    def _fill_mods(self):
        for c in self.mods.winfo_children():
            c.destroy()
        self.rows, self.boxes = [], []
        g = self.mods
        g.config(height=1)
        g.columnconfigure(0, weight=1)
        if self.item.mods:
            self.mods_head = label(g, t("Modifier"), DIM, 9)
            self.mods_head.grid(row=0, column=0, sticky="w")
            label(g, "" if self.item.built else "Item", DIM, 9).grid(row=0, column=1, sticky="e", padx=8)
            label(g, t("Suche ab"), DIM, 9).grid(row=0, column=2, sticky="e")
        for i, m in enumerate(self.item.mods, 1):
            var = tk.BooleanVar(value=m.enabled)
            text = (t(m.text) if m.kind in ("prop", "pseudo") else m.shown or m.text).replace("\n", " / ")
            extra = [t("Pflicht") if m.key else "", f"T{m.tier}" if m.tier else "", m.kind if m.kind not in ("explicit", "prop", "pseudo") else "", t(m.note)]
            extra = ", ".join(filter(None, extra))
            c = check(g, text + (f"  [{extra}]" if extra else ""), var, lambda m=m: self._ticked(m), TEXT if m.enabled else DIM)
            c.config(disabledforeground="#5a5347", wraplength=WIDTH - 185, font=(FONT, 9))
            c.grid(row=i, column=0, sticky="w")
            e = None
            if m.value is not None:
                label(g, "" if self.item.built else num(m.value), TEXT, 9).grid(row=i, column=1, sticky="e", padx=8)
                e = entry(g, 7)
                e.config(justify="right", font=(FONT, 9))
                e.grid(row=i, column=2, sticky="e", pady=1)
                manual = getattr(m, "manual", None)
                e.insert(0, num(m.bound(self.app.cfg["discount"] / 100) if manual is None else manual))
                e.bind("<Return>", lambda ev: self._search())
            self.rows.append((m, var, e))
            self.boxes.append(c)
        self._limit_ticks()
        if self.item.unknown:
            label(g, t("Nicht zugeordnet: {list}", list="; ".join(self.item.unknown)), WARN, 9, wrap=WIDTH - 40).grid(
                row=len(self.item.mods) + 1, column=0, columnspan=3, sticky="w", pady=(4, 0))
        if self.item.plain:
            label(g, t("Tipp: Kopiere mit Strg+Alt+C statt Strg+C. Dann kommen Stufen und Wertebereiche mit, und die Auswahl wird genauer."),
                  GOLD, 9, wrap=WIDTH - 40).grid(row=len(self.item.mods) + 2, column=0, columnspan=3, sticky="w", pady=(4, 0))

    def _ticked(self, m):
        m.dropped = False                           # ab jetzt entscheidet der Nutzer
        self._limit_ticks()

    def _limit_ticks(self):
        """Nur so viele Haken zulassen, wie die Trade-Seite in einer Suche annimmt."""
        on = [m for m, var, _ in self.rows if var.get()]
        full = False
        for (m, var, _), c in zip(self.rows, self.boxes):
            free = var.get() or trade.Client.fits(self.item, on + [m], self.app.cfg["base_only"])
            full = full or not free
            c.config(state="normal" if free else "disabled", fg=TEXT if var.get() else DIM)
        if self.rows:
            self.mods_head.config(text=t("Modifier: Maximum erreicht, erst einen Haken entfernen") if full else t("Modifier"), fg=WARN if full else DIM)

    def _show_used(self):
        for m, var, _ in self.rows:
            var.set(m.enabled)
        self._limit_ticks()

    def show_entry(self, entry):
        kind, data = entry["kind"], entry["data"]
        if kind == "result":
            self._show_used()
        if kind == "busy":
            self.set_busy(data)
        elif kind == "error":
            self.show_error(data)
        elif kind == "limit":
            self.show_limit(data)
        elif kind == "currency":
            self.show_currency(entry["item"], data, entry["prices"])
        else:
            self.show_result(data, entry["prices"])
        self.show_without(entry)
        self.show_history()

    def show_without(self, entry):
        """Item-Suche: Knopf und Ergebnis zu „Welcher Modifier macht es teuer?“"""
        g, r, item = self.parts, entry["data"], entry["item"]
        for c in g.winfo_children():
            c.destroy()
        g.pack_forget()
        every = [m for m in item.mods if m.enabled]
        mods = self.app.comparable(every) if item.built else []
        if entry["kind"] != "result" or "used" not in r or not mods or len(every) < (1 if item.base else 2) and "without" not in r:
            return
        g.pack(fill="x", pady=(8, 0), after=self.mods)
        g.columnconfigure(0, weight=1)
        w = r.get("without")
        if not w:
            button(g, t("Welcher Modifier macht es teuer?"), lambda: self.app.compare_mods(entry)).grid(row=0, column=0, sticky="w")
            label(g, t("Sucht je einmal ohne einen Wert, kostet {n} Prüfungen.", n=len(mods)) if len(mods) > 1 else t("Sucht einmal ohne den Wert, kostet 1 Prüfung."),
                  DIM, 9, wrap=180).grid(row=0, column=1, sticky="w", padx=(10, 0))
            self._fit()
            return
        for c in self.list.winfo_children():        # Platz schaffen: fünf Angebote reichen jetzt
            if c.winfo_manager() and 5 <= int(c.grid_info()["row"]) < len(r["listings"]):
                c.grid_remove()
        s = trade.summarize(r["listings"], entry["prices"]) if r["listings"] and not r["relaxed"] else None
        full = s and s["min_ex"]
        rows = sorted(w["rows"], key=lambda x: (x[3] is None, x[3] or 0))
        save = lambda x: 1 - x[3] / full if full and x[3] is not None else None
        name = lambda m: (m.shown or t(m.text)).replace("\n", " / ")
        busy = lambda d: t("Suche {a} von {b} …", a=len(d["rows"]) + 1, b=len(d["rows"]) + d["left"])
        head, color, top = busy(w), DIM, None
        if not w["left"]:
            part = save(rows[0]) if rows else None
            if part is None:
                head = t("Preis ohne einen der Werte")
            elif part >= .2:
                top = rows[0][0]
                head, color = t("Am meisten kostet: {m}", m=name(top)), GOLD
            else:
                head = t("Kein einzelner Wert macht es viel teurer.")
        self.line = 0

        def title(text, color, size=10, bold=True):
            label(g, text, color, size, bold, wrap=WIDTH - 60).grid(row=self.line, column=0, columnspan=3, sticky="w", pady=(6 if self.line and bold else 0, 3))
            self.line += 1

        def line(text, x, click):
            v, price = save(x), x[2]
            color = DIM if v is None or v < .2 else GREEN if v >= .5 else GOLD
            cells = [label(g, text, TEXT, 9, wrap=WIDTH - 210, cursor="hand2"), label(g, t("ab {p}", p=price) if price else t("keine Angebote"), color, 9, True, cursor="hand2"),
                     label(g, "" if v is None else f"−{v:.0%}" if v >= .005 else t("gleich") if v > -.005 else f"+{-v:.0%}", color, 9, cursor="hand2")]
            for k, c in enumerate(cells):
                c.grid(row=self.line, column=k, sticky="w" if not k else "e", padx=(0 if not k else 10, 0))
                c.bind("<ButtonRelease-1>", lambda e: click())
            self.line += 1
        title(head, color)
        for x in rows:
            line(t("ohne {m}", m=name(x[0])), x, lambda m=x[0]: self._leave_out(m))
        if w["note"]:
            title(w["note"], WARN, 9, False)
        elif rows and not w["left"]:
            title(t("Klick auf eine Zeile: so suchen"), DIM, 8, False)
        d, steps = r.get("tiers"), getattr(top, "steps", [])
        if d:
            title(t("Mit niedrigerer Stufe: {m}", m=name(r["tier_of"])) if not d["left"] else busy(d), GOLD if not d["left"] else DIM)
            for x in d["rows"]:
                line(f"T{x[0][0]}: {t('bis') if r['tier_of'].lower_better else t('ab')} {num(x[0][1])}", x, lambda v=x[0][1]: self._lower(r["tier_of"], v))
            if d["note"]:
                title(d["note"], WARN, 9, False)
        elif steps and not w["note"]:
            button(g, t("Niedrigere Stufen vergleichen ({n})", n=len(steps)), lambda: self.app.compare_tiers(entry, top)).grid(row=self.line, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self._fit()

    def _lower(self, m, value):
        for x, _, e in self.rows:
            if x is m and e:
                e.delete(0, "end")
                e.insert(0, num(value))
        self._search()

    def _leave_out(self, m):
        for x, var, _ in self.rows:
            if x is m:
                var.set(False)
        self._search()

    def _brief(self, entry):
        kind, data = entry["kind"], entry["data"]
        if kind == "busy":
            return "…", DIM
        if kind == "limit":
            return t("Limit, anklicken"), WARN
        if kind == "currency":
            n = trade.stack_size(entry["item"].raw)
            return trade.fmt_ex(data * n, entry["prices"]), GOLD
        first = data["listings"][:1] if kind == "result" else None
        if not first:
            return t("kein Preis"), WARN
        s = trade.summarize(data["listings"], entry["prices"])
        mid, v = s["mid"], self._verdict(data, s)
        return (t("ab {p}", p=trade.fmt_price(first[0]["amount"], first[0]["currency"])) + "  ·  "
                + t("Mitte {p}", p=trade.fmt_price(mid["amount"], mid["currency"]))), (
            v[1] if v else GOLD)

    def show_history(self):
        """Die vorher geprüften Items mit Preis, anklickbar."""
        self.tip.hide()                             # die Zeile unter der Maus wird gleich ersetzt
        for c in self.hist.winfo_children():
            c.destroy()
        self.hist.pack_forget()
        old = [h for h in self.app.history if h["job"] != self.app.job]
        if old:
            g = self.hist
            g.pack(fill="x", pady=(10, 0))
            g.columnconfigure(0, weight=1)
            tk.Frame(g, bg=LINE, height=1).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 5))
            label(g, t("Zuletzt geprüft"), DIM, 9).grid(row=1, column=0, sticky="w")
            clear = label(g, t("leeren"), DIM, 9, cursor="hand2")
            clear.grid(row=1, column=1, sticky="e")
            clear.bind("<ButtonRelease-1>", lambda e: self.app.clear_history())
            for i, h in enumerate(old, 2):
                item = h["item"]
                name = item.title if item.title == item.base_title else f"{item.title}, {item.base_title}"
                text, color = self._brief(h)
                a = label(g, name if len(name) < 44 else name[:42] + "…", RARITY.get(item.rarity, TEXT), 9, cursor="hand2")
                b = label(g, text, color, 9, True, cursor="hand2")
                a.grid(row=i, column=0, sticky="w")
                b.grid(row=i, column=1, sticky="e")
                for x in (a, b):
                    x.bind("<ButtonRelease-1>", lambda e, h=h: self.app.recall(h))
                self.tip.bind((a, b), lambda tip, item=item: tip.own(item))
        if self.visible:
            self._fit()

    def show_quota(self, text):
        if text == self.quota.cget("text"):
            return
        grow = bool(text) != bool(self.quota.cget("text"))
        self.quota.config(text=text)
        if grow:
            if text:
                self.quota.pack(anchor="w", pady=(8, 0), before=self.foot)
            else:
                self.quota.pack_forget()
            if self.visible:
                self._fit()

    def set_busy(self, text):
        self._clear_list()
        self.url = None
        self.price.config(text="…", fg=DIM)
        self.range.config(text="")
        self.info.config(text=text, fg=DIM)
        self._fit()

    def show_error(self, text):
        self._clear_list()
        self.price.config(text=t("Kein Preis"), fg=WARN)
        self.range.config(text="")
        self.info.config(text=text, fg=WARN)
        self._fit()

    def show_limit(self, limit):
        self._clear_list()
        self.range.config(text=t("Von der Trade-Seite gesperrt") if limit.server
                          else t("Vorsorgliche Pause, damit die Trade-Seite nicht sperrt"))
        self.info.config(text=t("Danach mit {key} neu prüfen oder unter „Zuletzt geprüft“ anklicken.", key=self.app.cfg["hotkey"]), fg=DIM)
        if limit.server:
            button(self.list, t("Jetzt versuchen"), self.app.retry).grid(row=0, column=0, sticky="w")
            label(self.list, t("Manchmal antwortet die Seite schon früher. Höchstens einmal pro Minute."), DIM, 9, wrap=WIDTH - 190).grid(
                row=0, column=1, sticky="w", padx=10)
        self.update_limit(max(0, limit.until - time.time()))
        self._fit()

    def update_limit(self, left):
        self.price.config(text=t("Frei in {t}", t=clock(left)), fg=WARN)

    def _clear_list(self):
        self.verdict.pack_forget()
        self.sure.pack_forget()
        for c in self.list.winfo_children():
            c.destroy()
        self.list.config(height=1)                  # leerer Frame behielte sonst seine alte Höhe

    def show_currency(self, item, value, prices):
        self._clear_list()
        self.price.config(text=trade.fmt_ex(value, prices), fg=GOLD)
        stack = trade.stack_size(item.raw)
        self.range.config(text=t("Stapel mit {n}: {p}", n=stack, p=trade.fmt_ex(value * stack, prices)) if stack > 1 else "")
        self.foot.pack_forget()
        thin = prices.is_thin(item.base)
        self._show_sure(prices.confidence(item.base), [t("kaum gehandelt")] if thin else ())
        near = prices.similar(item.base) if thin else None
        self.info.config(fg=WARN if thin else DIM, text=t("Aktueller Kurs von poe.ninja pro Stück.") + (
            "" if thin else " " + t("Eine Preisspanne gibt es dort nicht.")) + compare(near, prices))
        self._fit()

    def show_result(self, r, prices):
        self._clear_list()
        self.url = r["url"]
        s = trade.summarize(r["listings"], prices)
        if not s:
            self.show_error(t("Keine vergleichbaren Angebote, also keine Empfehlung. "
                              "Abschlag erhöhen oder unwichtige Modifier abwählen."))
            return

        def both(l, ex):
            text = trade.fmt_price(l["amount"], l["currency"])
            if ex is not None and l["currency"] not in ("exalted", "divine"):
                text += f" (≈ {trade.fmt_ex(ex, prices)})"
            return text
        if v := self._verdict(r, s):
            self.verdict.config(text=t(v[0]), fg=v[1])
            self.verdict.pack(anchor="w", before=self.price)
        self._show_sure(*trade.confidence(r, s, prices))
        self.price.config(text=t("ab {p}", p=both(s["min"], s["min_ex"])), fg=GOLD)
        self.range.config(text=t("Spanne {a} bis {b}", a=trade.fmt_price(s["min"]["amount"], s["min"]["currency"]),
                                 b=trade.fmt_price(s["max"]["amount"], s["max"]["currency"]))
                               + "   ·   " + t("Mitte {p}", p=both(s["mid"], s["mid_ex"])))
        total = f"{r['total']}" if r["total"] < 10000 else t("über 10000")
        text = t("{n} Treffer, {desc}.", n=total, desc=r["desc"]) + " " + (
            t("Spanne der {n} günstigsten.", n=r.get("span", s["count"])) if r["total"] > r.get("span", s["count"]) else t("Spanne aller Angebote."))
        if r.get("above"):
            text += "\n" + (t("Die meisten Vergleichswaffen haben viel mehr DPS. Deine ist vermutlich weniger wert.") if r["main"] in trade.DPS
                            else t("Die meisten Vergleichsitems haben viel höhere Abwehrwerte. Deins ist vermutlich weniger wert."))
        if r.get("before"):
            price, gone, new = r["before"]
            diff = [t("ohne {m}", m=m) for m in gone] + [t("mit {m}", m=m) for m in new]
            text += "\n" + t("Vorher ab {p}. Geändert: {list}", p=price, list="; ".join(diff))
        exact = r.get("exact") or []
        if exact:
            p = trade.fmt_price(exact[0]["amount"], exact[0]["currency"])
            text += "\n" + (t("Mit allen Werten gibt es nur alte Angebote, ab {p} (seit {t}). Sie stehen oben, der Preis kommt von ähnlichen.", p=p, t=age(exact[0]))
                            if all(map(trade.is_stale, exact)) else t("Die mit allen Werten haben viel mehr DPS, ab {p}. Sie stehen oben, der Preis kommt von ähnlichen.", p=p))
        elif r.get("no_exact") and not r.get("above"):
            text += "\n" + t("Kein Angebot hat alle Werte. Deins ist vermutlich mehr wert.")
        if s["stale"]:
            text += "\n" + (t("{a} von {b} stehen seit über 3 Tagen, die Mitte zählt nur neuere.", a=s["stale"], b=s["count"])
                            if s["fresh_only"] else t("{a} von {b} stehen seit über 3 Tagen.", a=s["stale"], b=s["count"]))
        if s["warn"]:
            text += "\n" + t("Vorsicht: Das günstigste Angebot liegt weit unter den nächsten, evtl. Lockangebot.")
        elif s["min_stale"]:
            text += "\n" + t("Schon das günstigste ist seit {t} unverkauft. Realistisch ist vermutlich weniger.",
                             t=age(s["min"]))
        if r.get("saved"):
            text += "\n" + t("Gespeichertes Ergebnis von {time} Uhr, keine neue Suche.", time=f"{datetime.fromtimestamp(r['saved']):%H:%M}")
        self.info.config(text=text, fg=WARN if s["warn"] or s["min_stale"] or r["relaxed"] or r.get("above") else DIM)
        g = self.list
        g.columnconfigure(1, weight=1)
        stats = self.app.parser.stats
        known = {l["item"].get("id") for l in exact if l.get("item")} - {None}
        rows = exact + [l for l in r["listings"] if not l.get("item") or l["item"].get("id") not in known]
        fits = [cmp.matches(r["wanted"], l["item"], stats) if l.get("item") and r["wanted"] else (0, 0) for l in rows]
        order = sorted(zip(fits, rows), key=lambda x: 0 if self.item.built else -x[0][0])      # die passendsten zuerst, bei Gleichstand und in der Item-Suche gilt die Preisfolge
        for i, ((ok, n), l) in enumerate(order):
            stale = trade.is_stale(l)
            cells = [label(g, trade.fmt_price(l["amount"], l["currency"]), DIM if stale else GOLD, 9, True)]
            cells[0].grid(row=i, column=0, sticky="w")
            color = match_color(ok, n) if n else DIM if stale else TEXT
            name = l["name"] if len(l["name"]) < 41 else l["name"][:39] + "…"
            cells.append(label(g, name, color, 9))
            cells[1].grid(row=i, column=1, sticky="ew", padx=10)
            if n:
                cells.append(label(g, f"{ok}/{n}", color, 9, True))
                cells[-1].grid(row=i, column=2, sticky="e", padx=(0, 10))
            main = r.get("main") and l.get("item") and cmp.properties(l["item"]).get(r["main"])
            unit = "DPS" if r.get("main") in trade.DPS else (r.get("main") or "").upper()       # AR, EV, ES wie unter Spielern üblich
            cells.append(label(g, f"{main:.0f} {unit}" if main else f"ilvl {l['ilvl']}" if l["ilvl"] else "", DIM, 9))
            cells[-1].grid(row=i, column=3, sticky="e")
            cells.append(label(g, age(l), WARN if stale else DIM, 9))
            cells[-1].grid(row=i, column=4, sticky="e", padx=(10, 0))
            if l.get("item"):
                self.tip.bind(cells, lambda tip, l=l: tip.listing(l, r["wanted"]))
            if url := self.app.client.offer_url(l, self.app.cfg["status"]):
                for c in cells:
                    c.config(cursor="hand2")
                    c.bind("<ButtonRelease-1>", lambda e, url=url: win.open_url(url))
        hints = t("Farbe: wie viele gesuchte Werte passen. Maus auf ein Angebot: Vergleich"), t("Klick auf ein Angebot: auf der Trade-Seite öffnen und dort kaufen")
        for k, text in enumerate(["  ·  ".join(hints)] if self.item.built else hints):
            label(g, text, DIM, 8).grid(row=len(order) + k, column=0, columnspan=5, sticky="w", pady=(0 if k else 2, 0))
        self._fit()

    # ---------- Bedienung ----------
    def _discount_changed(self):
        self.app.cfg["discount"] = int(self.discount.get().split()[0])
        self.app.save()
        for m, _, e in self.rows:
            if e:
                e.delete(0, "end")
                e.insert(0, num(m.bound(self.app.cfg["discount"] / 100)))
        self._search(again=True)

    def _status_changed(self):
        self.app.cfg["status"] = list(STATUS.values())[self.status.current()]
        self.app.save()
        self._search(again=True)

    def _search(self, again=False):
        """again: neuer Abschlag oder Angebotsart. Was das Tool selbst abgehakt hat, darf dann wieder mitsuchen."""
        for m, var, e in self.rows:
            m.enabled = var.get() or again and m.dropped
            m.dropped = False
            m.manual = None
            if e:
                try:
                    m.manual = float(e.get().replace(",", "."))
                except ValueError:
                    self.show_error(t("Ungültige Zahl bei: {m}", m=m.shown or t(m.text)))
                    return
        self.app.search(exact=not again)


class Busy:
    """Kleiner Balken an der Maus, solange der Bildschirm gelesen wird. Auf der Aufnahme selbst ist er unsichtbar."""
    WIDTH = 150

    def __init__(self, app):
        self.app, self.visible = app, False
        w = self.win = tk.Toplevel(app.root, bg=GOLD)
        w.withdraw()
        w.overrideredirect(True)
        w.attributes("-topmost", True, "-alpha", 0.98)      # ohne Deckkraft zeichnet Windows ein durchklickbares Fenster nicht
        b = tk.Frame(w, bg=BG, padx=10, pady=7)
        b.pack(padx=1, pady=1)
        self.text = label(b, "", TEXT, 9)
        self.text.pack(anchor="w")
        back = tk.Frame(b, bg=LINE, width=self.WIDTH, height=5)
        back.pack(pady=(5, 0))
        self.bar = tk.Frame(back, bg=GOLD, height=5)
        w.update_idletasks()
        self.ok = self._style()

    def _style(self):
        hwnd = win.toplevel_hwnd(self.win.winfo_id())
        win.never_activate(hwnd)
        return win.hide_from_capture(hwnd)

    def show(self, cur):
        if not self.ok:                                 # älteres Windows: der Balken würde mitgelesen
            return
        self.text.config(text=t("Lese Bildschirm …"))
        self.goal = self.part = 0.0
        self.step(0.35)
        self.win.geometry(f"+{cur[0] + 22}+{cur[1] + 22}")
        before = win.foreground()
        self.win.deiconify()
        self.win.lift()
        self.win.update_idletasks()
        self._style()
        if before and win.foreground() != before:
            win.focus(before)
        self.visible = True
        self._move()

    def step(self, goal):
        self.goal = goal

    def _move(self):
        """Läuft auf die erreichte Stufe zu, damit man sieht, dass etwas passiert."""
        if self.visible:
            self.part += (self.goal - self.part) * 0.2
            self.bar.place(x=0, y=0, width=max(1, round(self.WIDTH * self.part)))
            self.win.after(25, self._move)

    def hide(self):
        if self.visible:
            self.visible = False
            self.win.withdraw()


class Tags:
    """Preise direkt an den Items im Currency Exchange. Ein Bild vom Moment des Tastendrucks: sobald sich darunter etwas
    ändern kann (Klick, Mausrad, Spiel verlassen), verschwinden sie, damit nie ein Preis am falschen Item steht."""
    KEY = "#010203"                                     # durchsichtig
    COLOR = {"exalted": "#ffd777", "chaos": "#ff9d5c", "divine": "#f4f4f4"}

    def __init__(self, app):
        self.app, self.visible, self.wheel = app, False, win.Wheel()
        w = self.win = tk.Toplevel(app.root, bg=self.KEY)
        w.withdraw()
        w.overrideredirect(True)
        w.attributes("-topmost", True, "-transparentcolor", self.KEY)
        self.canvas = tk.Canvas(w, bg=self.KEY, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)

    def hide(self):
        if self.visible:
            self.visible = False
            self.wheel.close()
            self.win.withdraw()

    def show(self, spots, pitch, prices, rect, hwnd, none=()):
        """none: Items ohne Bestand, ihre Preise bleiben grau."""
        self.hide()
        self.what = spots, pitch, prices, rect, none
        old = prices.outdated()
        n = self._draw(old)
        before = win.foreground()
        self.win.update_idletasks()
        win.never_activate(win.toplevel_hwnd(self.win.winfo_id()))
        self.win.deiconify()
        self.win.update_idletasks()
        win.never_activate(win.toplevel_hwnd(self.win.winfo_id()))      # deiconify setzt den Fensterstil zurück
        if before and win.foreground() != before:
            win.focus(before)
        self.visible, self.hwnd = True, hwnd
        self.wheel.open()
        self.app.set_status(t("Currency Exchange: {n} Preise eingeblendet.", n=n))
        self._watch()
        if old:                                         # erst zeigen, dann neuere Kurse holen und an Ort und Stelle tauschen
            what = self.what
            threading.Thread(target=lambda: (prices.refresh(True), self.app.post(lambda: self._draw() if self.visible and self.what is what else None)),
                             daemon=True).start()

    def _draw(self, loading=False):
        spots, pitch, prices, rect, none = self.what
        c, n = self.canvas, 0
        c.delete("all")
        size = max(11, round(pitch * 0.05))
        font = (FONT, -size, "bold")
        for name, right, bottom in spots:
            hit = prices.ratio(name)
            text, pair, cur = hit or ("–", "", "")
            color = self.COLOR.get("exalted" if pair else cur, TEXT) if hit and name not in none else DIM
            n += bool(hit)
            if hit and prices.is_thin(name):
                text = "~ " + text
            y = bottom + pitch * 0.02
            item = c.create_text(right - size * 0.45, y, text=text, anchor="e", font=font, fill=color)
            l, t_, r, b = c.bbox(item)
            if pair:
                small = c.create_text(l - size * 0.55, y, text=pair, anchor="e", font=(FONT, -max(10, round(size * 0.85))), fill=DIM if name in none else self.COLOR.get(cur, DIM))
                l = c.bbox(small)[0]
            c.create_rectangle(l - size * 0.35, y - size * 0.66, r + size * 0.35, y + size * 0.66, fill=BG, outline=LINE)
            c.tag_raise(item)
            if pair:
                c.tag_raise(small)
        x, y = max(s[1] for s in spots), min(s[2] for s in spots) - pitch * 0.3         # über der rechten Spalte ist Platz
        text = t("Kurse von {time}", time=f"{datetime.fromtimestamp(prices.stamp):%H:%M}") + (" …" if loading else "")
        item = c.create_text(x - size * 0.45, y, text=text, anchor="e", font=(FONT, -size), fill=DIM)
        l, t_, r, b = c.bbox(item)
        c.create_rectangle(l - size * 0.35, y - size * 0.66, r + size * 0.35, y + size * 0.66, fill=BG, outline=LINE)
        c.tag_raise(item)
        l, top, r, b = c.bbox("all")                    # nur so groß wie nötig
        c.config(scrollregion=(l, top, r, b), xscrollincrement=1, yscrollincrement=1)
        c.xview_moveto(0), c.yview_moveto(0)
        self.win.geometry(f"{r - l}x{b - top}+{rect[0] + l}+{rect[1] + top}")
        return n

    def _watch(self):
        if not self.visible:
            return
        if self.wheel.turned() or win.mouse_down() or win.foreground() != self.hwnd:
            self.hide()
        else:
            self.win.after(25, self._watch)


class Inline(Overlay):
    """Ergebnis der Item-Suche, im Hauptfenster direkt unter den gewählten Modifiern statt im Preisfenster."""

    def __init__(self, app, finder):
        self.finder = finder
        super().__init__(app)
        self.sub.pack_forget()
        self.title.config(font=(FONT, 11, "bold"))
        for x in (self.title, self.price, self.range, self.sure, self.info, self.quota):
            x.config(wraplength=720)
        for x in self.foot.winfo_children():        # Knöpfe und Angebotsart stehen schon in der Auswahl darüber
            x.pack_forget()
        self.foot.config(height=1)
        self.price.config(font=(FONT, 15, "bold"))
        self.scroll.pack(fill="both", expand=True, pady=(4, 0), before=self.foot)       # nur die Liste scrollt, der Preis bleibt stehen

    def _window(self):
        self.win = tk.Frame(self.finder.win, bg=BG)
        tk.Frame(self.win, bg=GOLD, height=2).pack(fill="x", pady=(0, 8))         # Trennlinie zur Auswahl
        self.body = tk.Frame(self.win, bg=BG)
        self.body.pack(fill="both", expand=True)
        self.scroll = tk.Frame(self.body, bg=BG)
        self.canvas = tk.Canvas(self.scroll, bg=BG, highlightthickness=0, bd=0, yscrollincrement=24, height=1)
        self.bar = ttk.Scrollbar(self.scroll, command=self.canvas.yview)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.config(yscrollcommand=self.bar.set)
        self.inner = tk.Frame(self.canvas, bg=BG)
        inner = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self._fit())
        self.canvas.bind("<Configure>", lambda e: (self.canvas.itemconfig(inner, width=e.width), self._fit()))

    def movable(self, *widgets):
        pass

    def _fit(self, h=None):
        """Scrollbalken nur, wenn nicht alles hineinpasst."""
        need = self.inner.winfo_reqheight()
        self.canvas.config(scrollregion=(0, 0, 1, need))
        if need > self.canvas.winfo_height() > 1:
            self.bar.pack(side="right", fill="y", before=self.canvas)
        else:
            self.bar.pack_forget()
            self.canvas.yview_moveto(0)

    def show_item(self, item, place, keep=False):
        self.visible = True
        super().show_item(item, None, keep=True)
        self.finder.show()
        self.finder.toggle(False)
        self.canvas.yview_moveto(0)
        self.finder.arrange()

    def hide(self):
        if self.visible:
            self.visible = False
            self.tip.hide()
            self.finder.arrange()

    def changed(self):
        """Auswahl geändert: Das Ergebnis darunter gehört noch zur vorigen Suche."""
        if self.visible:
            self.title.config(text=t("Auswahl geändert. Klick auf „Preise suchen“ für neue Preise."), fg=WARN)

    def show_history(self):
        self.tip.hide()                             # „Zuletzt geprüft“ steht im Preisfenster

    def _fill_mods(self):
        self.rows, self.boxes = [], []              # die Modifier stehen schon darüber

    def _show_used(self):
        pass

    def _apply(self):
        self.finder.sync(self.item)
        self.title.config(text=self.item.title, fg=RARITY.get(self.item.rarity, GOLD))
        self.canvas.yview_moveto(0)
        self.app.search(exact=True)

    def _lower(self, m, value):
        m.manual = value
        self._apply()

    def _leave_out(self, m):
        m.enabled = False
        self._apply()


class Finder:
    """Item-Suche, der linke Bereich des Hauptfensters: Item oder Itemart wählen oder ein kopiertes Item einfügen, nur gültige Modifier anhaken."""
    SIZE, SMALL = (820, 940), 700                  # passt mit Titel- und Taskleiste auf 1050 Pixel Höhe
    COLOR = {"normal": RARITY["Normal"], "unique": RARITY["Unique"], "gem": RARITY["Gem"], "currency": "#c8b98a"}
    START = "Gib einen Namen ein oder wähle eine Itemart, dann stehen hier nur gültige Modifier."
    SIDE = {0: "Präfixe", 1: "Suffixe", 2: "Verderbte Modifier", 3: "Modifier"}

    def __init__(self, app):
        self.app, self.data, self.target, self.sent = app, finder.Data(), None, None
        self.picks, self.props, self.hits, self.timer = {}, {}, [], None
        self.filled = None                          # Name, den das Tool beim Einfügen selbst eingetragen hat
        self.stars = []                             # beliebte Modifier der gewählten Itemart
        self.inputs, self.choice = {}, []           # Modifier -> Eingabefelder, Zeilen der Auswahlliste
        w = self.win = tk.Frame(app.root, bg=BG, padx=16, pady=12, highlightthickness=1, highlightbackground=LINE)
        w.grid_propagate(False)
        app.root.bind("<Escape>", lambda e: self._escape())
        w.columnconfigure(1, weight=1)
        w.rowconfigure(9, weight=1)
        label(w, t("Name oder Item")).grid(row=0, column=0, sticky="w", padx=(0, 12), pady=3)
        top = tk.Frame(w, bg=BG)
        top.grid(row=0, column=1, sticky="ew", pady=3)
        self.name = entry(top, 30)
        self.name.pack(side="left", fill="x", expand=True)
        button(top, t("Einfügen"), lambda: self.paste(True)).pack(side="left", padx=(8, 0))
        self.name.bind("<<Paste>>", lambda e: self.paste())
        self.name.bind("<KeyRelease>", self._typed)
        self.name.bind("<Down>", lambda e: self._move(1))
        self.name.bind("<Up>", lambda e: self._move(-1))
        self.name.bind("<Return>", lambda e: self._take())
        self.list = tk.Listbox(w, height=8, bg=PANEL, fg=TEXT, selectbackground=LINE, selectforeground=GOLD, relief="flat", bd=0,
                               highlightthickness=1, highlightbackground=LINE, font=(FONT, 10), activestyle="none", exportselection=False)
        self.list.bind("<ButtonRelease-1>", lambda e: self._take())
        self.list.bind("<Return>", lambda e: self._take())
        label(w, t("Itemart")).grid(row=2, column=0, sticky="w", padx=(0, 12), pady=3)
        self.hint = label(w, t("Strg+V: kopiertes Item oder Bild aus einem Guide einfügen (Bildausschnitt mit Win+Umschalt+S)") if win.SCREEN
                          else t("Strg+V: kopiertes Item oder Text aus einem Guide einfügen"), DIM, 9)
        self.hint.grid(row=1, column=1, sticky="w", pady=(0, 4))
        self.hint.lower()                           # die Trefferliste liegt darüber
        kinds = tk.Frame(w, bg=BG)
        kinds.grid(row=2, column=1, sticky="ew", pady=3)
        kinds.columnconfigure((0, 1), weight=1, uniform="k")
        self.kind = ttk.Combobox(kinds, state="readonly", height=20, values=[finder.own(c[0], c[1]) for c in self.data.classes])
        self.kind.grid(row=0, column=0, sticky="ew")
        self.kind.bind("<<ComboboxSelected>>", lambda e: self._kind_changed())
        self.variant = ttk.Combobox(kinds, state="readonly", height=20)
        self.variant.bind("<<ComboboxSelected>>", lambda e: self._variant_changed())
        self.head = label(w, t(self.START), DIM, wrap=760)
        self.head.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 2))
        self.values = tk.Frame(w, bg=BG)
        self.values.grid(row=4, column=0, columnspan=2, sticky="w")
        box = self.box = tk.Frame(w, bg=BG)         # gewählte Modifier, darunter „+“ und die Liste zum Hinzufügen
        table = tk.Frame(box, bg=BG)
        table.pack(fill="x")
        self.canvas = tk.Canvas(table, bg=BG, highlightthickness=0, bd=0, height=1)
        self.bar = ttk.Scrollbar(table, command=self.canvas.yview)
        self.canvas.pack(side="left", fill="x", expand=True)
        self.canvas.config(yscrollcommand=self.bar.set, yscrollincrement=24)
        self.rows = tk.Frame(self.canvas, bg=BG)
        inner = self.canvas.create_window(0, 0, window=self.rows, anchor="nw")
        self.rows.columnconfigure(0, weight=1)
        self.rows.bind("<Configure>", lambda e: self._fit())
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(inner, width=e.width))
        box.bind("<Configure>", lambda e: self._fit())
        self.plus = button(box, "", self.toggle)
        menu = self.menu = tk.Frame(box, bg=BG)
        line = tk.Frame(menu, bg=BG)
        line.pack(fill="x", pady=(0, 6))
        label(line, t("Modifier suchen")).pack(side="left", padx=(0, 12))
        self.filter = entry(line, 30)
        self.filter.pack(side="left", fill="x", expand=True)
        self.filter.bind("<KeyRelease>", lambda e: e.keysym in ("Return", "Down", "Escape") or self._later())
        self.filter.bind("<Return>", lambda e: self._add_first())
        self.filter.bind("<Down>", lambda e: self._to_list())
        scroll = ttk.Scrollbar(menu)
        scroll.pack(side="right", fill="y")
        self.more = tk.Listbox(menu, height=3, bg=PANEL, fg=TEXT, selectbackground=LINE, selectforeground=GOLD, relief="flat", bd=0, highlightthickness=1,
                               highlightbackground=LINE, font=(FONT, 10), activestyle="none", exportselection=False, yscrollcommand=scroll.set)
        scroll.config(command=self.more.yview)
        self.more.pack(side="left", fill="both", expand=True)
        self.more.bind("<ButtonRelease-1>", lambda e: self._add_at(self.more.nearest(e.y)))
        self.more.bind("<Return>", lambda e: self._add_at(self.more.index("active")))
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            app.root.bind(ev, self._wheel)
        foot = tk.Frame(w, bg=BG)
        foot.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.clean = tk.BooleanVar(value=True)
        check(foot, t("Ohne verderbte Items"), self.clean, self.changed).pack(side="left")
        self.status = ttk.Combobox(foot, state="readonly", width=19, values=[t(k) for k in STATUS])
        self.status.current(list(STATUS.values()).index(app.cfg["status"]))
        self.status.pack(side="left", padx=(12, 0))
        self.status.bind("<<ComboboxSelected>>", lambda e: self._status_changed())
        button(foot, t("Preise suchen"), self.search).pack(side="right")
        button(foot, t("Trade-Seite"), lambda: self.search(web=True)).pack(side="right", padx=6)
        button(foot, t("Leeren"), self.clear).pack(side="right")
        self.note = label(w, "", DIM, 9, wrap=780)
        self.note.grid(row=8, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.result = Inline(app, self)
        self._place()

    # ---------- Fenster ----------
    def _place(self):
        """Größe passend zum Bildschirm, Lage wie beim letzten Mal."""
        r, main, pos = self.app.root, self.app.main, self.app.cfg["positions"]
        r.update_idletasks()
        new, old = pos.get("window"), pos.get("main")           # main: bis 0.9.55, Lage ohne die Item-Suche
        at = next((p for p in (new, old) if p and win.on_screen(p[0] + 60, p[1] + 20)), None)
        if self.app.placed:
            at = new = [r.winfo_x(), r.winfo_y()]              # Sprache gewechselt: Fenster bleibt, wo es ist
        l, top, right, bottom = win.monitor_rect(*((at[0] + 60, at[1] + 20) if at else (r.winfo_pointerx(), r.winfo_pointery())))
        w = max(self.SMALL, min(self.SIZE[0], right - l - main.winfo_reqwidth() - 20))
        h = max(main.winfo_reqheight(), min(self.SIZE[1], bottom - top - 100))
        self.win.config(width=w, height=h)
        self.win.grid(row=0, column=0, sticky="ns")
        full = w + main.winfo_reqwidth()
        x, y = at if at else (l + (right - l - full) // 2, top + (bottom - top - h) // 3)
        if at and at is not new:
            x -= w
        r.geometry(f"+{max(l, x)}+{max(top, min(y, bottom - h - 90))}")
        self.app.placed = True
        self.name.focus_set()

    def show(self):
        self.app.root.deiconify()
        self.app.root.lift()

    def arrange(self):
        """Auswahl oben, Ergebnis darunter. Solange die Liste hinter „+“ offen ist, hat sie den Platz."""
        below = self.result.visible and not self.opened()
        self.win.rowconfigure(6, weight=1 if self.opened() else 0)               # Knöpfe stehen immer direkt unter den Modifiern
        self.win.rowconfigure(9, weight=0 if self.opened() else 1)
        if below:
            self.result.win.grid(row=9, column=0, columnspan=2, sticky="nsew", pady=(10, 0))
        else:
            self.result.win.grid_remove()
        self._fit()

    def changed(self):
        self.result.changed()

    def _status_changed(self):
        self.app.cfg["status"] = list(STATUS.values())[self.status.current()]
        self.app.save()
        self.app.overlay.status.current(self.status.current())
        self.changed()

    def sync(self, it):
        """Im Preisvergleich angeklickte Änderung in die Auswahl übernehmen."""
        if it is not self.sent:                     # älteres Ergebnis, die Auswahl ist schon eine andere
            return
        for m in it.mods:
            if m.kind == "prop":
                self.props[m.prop].delete(0, "end")
                self.props[m.prop].insert(0, num(m.manual) if m.enabled and m.manual is not None else "")
            elif m.part:
                pick, p = m.part
                if not m.enabled:
                    p.limit = None
                    p.off = not pick.sure
                elif m.manual != p.limit:
                    p.limit, pick.tier = m.manual, None
        self.picks = {i: p for i, p in self.picks.items() if not all(x.off or x.twin for x in p.parts)}
        self._fill()

    def _escape(self):
        if self.list.winfo_ismapped():
            self.list.grid_remove()
        elif self.opened():
            self.toggle(False)
        else:
            self.result.hide()

    def _wheel(self, e):
        canvas, rows = next(((c, r) for c, r in ((self.result.canvas, self.result.inner), (self.canvas, self.rows)) if str(e.widget).startswith(str(c))), (self.canvas, self.rows))
        if str(e.widget).startswith(str(canvas)) and rows.winfo_height() > canvas.winfo_height():
            canvas.yview_scroll(-2 if e.num == 4 or e.delta > 0 else 2, "units")

    def say(self, text="", warn=False):
        self.note.config(text=text, fg=WARN if warn else DIM)

    # ---------- Einfügen ----------
    def paste(self, must=False):
        """Kopiertes Item übernehmen. Anderer Text landet wie gewohnt im Namensfeld, außer beim Knopf (must)."""
        text = (win.get_clipboard() or "").strip()
        if link.ITEM.match(text):
            self.take_item(text)
        elif "\n" in text:
            self.take_guide(text.splitlines())
        elif not text and win.has_picture():
            self.say(t("Lese das Bild …"))
            threading.Thread(target=self._read_picture, daemon=True).start()
        elif must:
            self.say(t("Kopiere ein Item im Spiel, Text aus einem Guide oder einen Bildausschnitt (Win+Umschalt+S), dann hier einfügen.") if win.SCREEN
                     else t("Kopiere ein Item im Spiel oder Text aus einem Guide, dann hier einfügen."), True)
        else:
            return None
        return "break"

    def _read_picture(self):
        """Bildausschnitt aus einem Guide. Er wird nur hier auf dem PC gelesen."""
        try:
            readings, error = [self.app.ocr.picture(f) for f in (2.0, 1.5, 2.5)], None      # einzelne Zahlen gehen je nach Größe verloren
        except (scan.ScanError, OSError, ValueError) as e:
            readings, error = [], str(e)
        self.app.post(lambda: self.say(error, True) if error else self.take_guide(*readings))

    def take_guide(self, *readings):
        """Empfohlenes Item aus einem Guide: Name, Basis oder Itemart und die genannten Modifier, Werte mit dem eingestellten Abschlag."""
        name, kind = next((x for x in map(self.data.guide_target, readings) if x != (None, None)), (None, None))
        if not name and kind is None:
            kind = self.kind.current()                      # schon gewählte Itemart gilt
            if kind < 0:
                return self.say(t("Im Text steht keine Itemart und kein bekanntes Item. Wähle erst die Itemart und füge dann noch einmal ein."), True)
        unique = name and len(name) < 6
        c, v = (name[5], name[6]) if name and not unique else (kind, 0)
        target = self.data.by_name(name) if unique else self.data.by_class(c, v)
        ids, left, head = ({}, [], {}) if unique else self.data.guide(target, readings)          # ein Unique hat seine eigenen Modifier
        extra, off = [], self.app.cfg["discount"]
        if not unique and not ids and not head:
            return self.say(t("Keinen passenden Modifier erkannt. Nimm den Bildausschnitt möglichst nah am Text auf."), True)
        self.clear()
        if unique:
            self.name.insert(0, self.data.describe(name)[0])
            self.filled = self.name.get()
        else:
            self.kind.current(c)
            self._variants(v)
        self._show(target)
        if not unique:
            self.picks = {i: self.data.pick(i) for i in ids}
            for i, v in ids.items():
                p = self.picks[i].parts[0]
                if v is not None and p.span:
                    p.least = Mod(p.text.replace("#", "1"), "explicit", -abs(v) if p.lower else v, lower_better=p.lower, key=True).bound(off / 100)
            for p, v in head.items():
                self.props[p].delete(0, "end")
                self.props[p].insert(0, num(Mod("", "prop", v).bound(off / 100)))
            while self.picks and not self._fits():
                extra.insert(0, self.picks.popitem()[0])
            self._fill()
        names = lambda found: "; ".join(self.data.title(i).replace("\n", " / ") for i in found)
        self.say(" ".join(filter(None, (
            t("Unique aus dem Guide erkannt. Gesucht wird nach dem Namen, Werte kannst du erhöhen.") if unique
            else t("Aus dem Guide übernommen, mit {n} % Abschlag auf die Werte.", n=off) if head or any(v is not None for v in ids.values())
            else t("Aus dem Guide übernommen. Wie hoch die Werte sein sollen, legst du bei „Stufe“ oder „Ab“ fest."),
            t("Nicht übernommen: {list}", list=names(extra)) if extra else "",
            t("Auf diesem Item nicht möglich: {list}", list="; ".join(left)) if left else ""))))

    def take_item(self, text):
        if not self.app.parser:
            return self.say(t("Daten werden noch geladen, bitte gleich noch einmal."), True)
        try:
            it = self.app.parser.parse(text)
        except ParseError as e:
            return self.say(str(e), True)
        off = self.app.cfg["discount"]
        got = self.data.from_item(it, trade.Client.plan(trade.Client.__new__(trade.Client), it)[0][0][0], off / 100)
        if not got:
            return self.app.check_text(text, None)              # kennt die Item-Suche nicht: normale Preisprüfung
        target, picks, props, left, name = got
        self.clear()
        self.name.insert(0, it.shown_name or it.name or self.data.describe(name)[0] if it.rarity == "Unique" else self.data.describe(name)[0])
        self.filled = self.name.get()
        if len(name) > 5:
            self.kind.current(name[5])
            self._variants(name[6])
        self.clean.set(not it.corrupted)
        self._show(target)
        for p, v in props.items():
            self.props[p].insert(0, num(v))
        for i in target.sure:
            picks.setdefault(i, self.picks[i])
        self.picks = picks
        while not self._fits() and self.picks:
            i = next(reversed(self.picks))
            left.insert(0, self.data.title(i).replace("\n", " / "))
            del self.picks[i]
        self._fill()
        self.say(" ".join(filter(None, (
            t("Aus deinem Item übernommen, mit {n} % Abschlag auf die Werte.", n=off),
            t("Nicht übernommen: {list}", list="; ".join(left).replace("\n", " / ")) if left else "",
            t("Das Item ist nicht identifiziert, seine Modifier sind deshalb unbekannt.") if it.unidentified else ""))))

    # ---------- Name ----------
    def _typed(self, e):
        if e.keysym in ("Up", "Down", "Return", "Escape"):
            return
        if self.name.get() == self.filled:          # Loslassen von Strg+V nach dem Einfügen ist keine Eingabe
            return
        self.filled = None
        self.hits = self.data.find(self.name.get())
        self.list.delete(0, "end")
        for i, n in enumerate(self.hits):
            name, sort, color = self.data.describe(n)
            self.list.insert("end", f" {name}   ({sort})")
            self.list.itemconfig(i, fg=self.COLOR[color])
        if self.hits:
            self.list.config(height=min(8, len(self.hits)))
            self.list.grid(row=1, column=1, sticky="ew")
        else:
            self.list.grid_remove()
        self.say(t("Kein Item mit diesem Namen gefunden.") if not self.hits and len(self.name.get().strip()) > 2 else "")

    def _move(self, step):
        if self.hits:
            at = self.list.curselection()
            at = (at[0] + step) % len(self.hits) if at else 0
            self.list.selection_clear(0, "end")
            self.list.selection_set(at)
            self.list.see(at)
        return "break"

    def _take(self):
        if not self.hits:
            return
        n = self.hits[(self.list.curselection() or (0,))[0]]
        self.name.delete(0, "end")
        self.name.insert(0, self.data.describe(n)[0])
        self.hits = []
        self.list.grid_remove()
        for c in (self.kind, self.variant):
            c.set("")
        self.variant.grid_remove()
        if len(n) > 5:
            self.kind.current(n[5])
        self._show(self.data.by_name(n))

    # ---------- Itemart ----------
    def _kind_changed(self):
        self.name.delete(0, "end")
        self.kind.selection_clear()
        self._variants(0)
        self._variant_changed(True)

    def _variants(self, v):
        variants = self.data.classes[self.kind.current()][4]
        self.variant["values"] = [finder.own(v[0], v[1]) or t("Alle Arten") for v in variants]
        self.variant.current(v)
        if len(variants) > 1:
            self.variant.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        else:
            self.variant.grid_remove()

    def _variant_changed(self, fresh=False):
        """fresh: andere Itemart, also auch andere beliebte Modifier"""
        self.name.delete(0, "end")
        self.variant.selection_clear()
        c, v = self.kind.current(), self.variant.current()
        self._show(self.data.by_class(c, v), self.data.needs(c, v), fresh)

    def clear(self):
        self.target, self.picks, self.hits = None, {}, []
        for e in (self.name, self.filter):
            e.delete(0, "end")
        self.kind.set("")
        self.clean.set(True)
        self.result.hide()
        for x in (self.variant, self.list, self.box):
            x.grid_remove()
        self.toggle(False)
        for c in self.values.winfo_children() + self.rows.winfo_children():
            c.destroy()
        self.head.config(text=t(self.START), fg=DIM, font=(FONT, 10))
        self.say()
        self.name.focus_set()

    # ---------- Modifier ----------
    def _show(self, target, needs=(), fresh=True):
        self.picks = {i: p for i, p in self.picks.items() if not p.sure and not (p.auto and (fresh or i not in target.mods))}
        self.target, gone = target, [i for i in self.picks if i not in target.mods]
        for i in gone:
            del self.picks[i]
        self.say(t("Diese Modifier kann das Item nicht haben, deshalb sind sie entfernt: {list}", list="; ".join(self.data.title(i).replace("\n", " / ") for i in gone))
                 if gone else t("Alle Modifier mit veränderlichem Wert sind schon dabei. Erhöhe bei „Ab“, was dir wichtig ist. Der Rest bleibt egal.") if target.sure
                 else t("Die Werte dieses Uniques sind bei jedem Exemplar gleich.") if target.name and not any(self.data.mods[i][0] != 2 for i in target.mods) else "", bool(gone))
        ticked, top = self.data.popular(target)
        self.stars = [*ticked, *top]
        if ticked and not self.picks and not gone:
            for i in ticked:
                self.picks[i] = self.data.pick(i)
                self.picks[i].auto = True
            self.say(t("Zwei beliebte Modifier sind schon dabei, weitere haben in der Liste ein ★. Mit ✕ nimmst du sie weg.") if len(ticked) > 1
                     else t("Ein beliebter Modifier ist schon dabei, weitere haben in der Liste ein ★. Mit ✕ nimmst du ihn weg."))
        for i in target.sure:
            self.picks[i] = self.data.pick(i)
            self.picks[i].sure = True
        self.head.config(text=target.title, fg=self.COLOR[target.color], font=(FONT, 12, "bold"))
        for c in self.values.winfo_children():
            c.destroy()
        self.props = {}
        fields = [(p, t(PROP_LABEL[p])) for p in target.props] + ([("gem", t("Gemmenlevel"))] if target.gem else [])
        for p, text in fields:
            label(self.values, text + " " + t("ab"), DIM, 9).pack(side="left", padx=(0, 5))
            e = self.props[p] = entry(self.values, 6)
            e.insert(0, "1" if p in needs else "")
            e.bind("<Return>", lambda ev: self.search())
            e.bind("<KeyRelease>", lambda ev: ev.char.isprintable() and ev.char and self.changed())
            e.pack(side="left", padx=(0, 14), pady=4)
        self.result.hide()
        self.toggle(False)
        if target.mods:
            self.box.grid(row=6, column=0, columnspan=2, sticky="nsew", pady=(6, 0))
        else:
            self.box.grid_remove()
        self._fill()

    def _later(self):
        if self.timer:
            self.win.after_cancel(self.timer)
        self.timer = self.win.after(150, self._list)

    def _fill(self):
        """Nur die gewählten Modifier. Alle anderen stehen in der Liste hinter „+“."""
        for c in self.rows.winfo_children():
            c.destroy()
        self.inputs = {}
        self.canvas.yview_moveto(0)
        side = lambda i: (3, 0, 1, 2).index(self.data.mods[i][0])
        chosen = sorted(self.picks, key=side)
        if chosen:
            tiers = any(self.data.mods[i][0] != 3 for i in chosen)
            for k, text in enumerate(("", "Stufe" if tiers else "", "Ab", "Möglich", "Pflicht" if any(not self.picks[i].sure for i in chosen) else "")):
                label(self.rows, text and t(text), DIM, 9).grid(row=0, column=k, sticky="w" if k < 4 else "", padx=(8 if k else 0, 0))
        else:
            tk.Frame(self.rows, bg=BG, height=1).grid(row=0, column=0)
        n, last = 0, None
        for i in chosen:
            kind = self.data.mods[i][0]
            if kind != last:                        # Überschrift, die erste steht in der Zeile mit den Spaltennamen
                label(self.rows, t(self.SIDE[kind]), GOLD, 9, True).grid(row=n, column=0, sticky="w", pady=(4 if n else 0, 0))
                n, last = n + 1, kind
            n += self._row(i, n)
        self._list()
        self._fit()

    def _fit(self):
        """Die Tabelle ist so hoch wie ihr Inhalt. Wird es eng, bekommt sie einen Scrollbalken."""
        need, room = self.rows.winfo_reqheight(), self.box.winfo_height() - self.plus.winfo_reqheight() - 16
        if not self.opened():
            room = max(110, self.win.winfo_height() * (3 if self.result.visible else 6) // 10)                   # den Rest braucht das Ergebnis
        high = max(1, min(need, max(90, int(room * .5)) if self.opened() else max(60, room)))
        self.canvas.config(height=high, scrollregion=(0, 0, 1, need))
        if need > high:
            self.bar.pack(side="right", fill="y", before=self.canvas)
        else:
            self.bar.pack_forget()

    def _text(self, i):
        return self.data.title(i).replace("\n", " / ") + (f"  [{t(finder.DES)}]" if self.data.mods[i][1] else "")

    # ---------- Liste hinter „+“ ----------
    def opened(self):
        return bool(self.menu.winfo_manager())

    def toggle(self, on=None):
        on = not self.opened() if on is None else on
        self.filter.delete(0, "end")
        if on:
            self.menu.pack(fill="both", expand=True, pady=(8, 0))
            self.filter.focus_set()
        else:
            self.menu.pack_forget()
        if self.target:
            self._list()
            self.arrange()

    def _list(self):
        """Alle noch nicht gewählten Modifier, die das Item haben kann, beliebte zuerst."""
        self.timer = None
        self.plus.config(text=t("– Liste schließen") if self.opened() else t("+ Modifier hinzufügen"))
        if self.opened() or any(i not in self.picks for i in self.target.mods):
            self.plus.pack(anchor="w", pady=(8, 0), **({"before": self.menu} if self.opened() else {}))
        else:
            self.plus.pack_forget()                 # dieses Item hat keine weiteren
        self.more.delete(0, "end")
        self.choice = []
        if not self.opened():
            return
        for side, found in self.data.groups(self.target, self.filter.get()):
            found = [i for i in found if i not in self.picks]
            if found:
                self._line(t(self.SIDE[side]), None)
            for i in sorted(found, key=lambda i: self.stars.index(i) if i in self.stars else 99):
                self._line("    " + self._text(i) + ("  ★" if i in self.stars else ""), i)
        if not self.choice:
            self._line(t("Kein passender Modifier. Dieses Item kann ihn nicht haben."), None)

    def _line(self, text, i):
        self.more.insert("end", text)
        self.choice.append(i)
        if i is None:
            self.more.itemconfig("end", fg=GOLD, selectbackground=PANEL)

    def _to_list(self):
        k = next((k for k, i in enumerate(self.choice) if i is not None), None)
        if k is not None:
            self.more.focus_set()
            self.more.activate(k)
            self.more.selection_set(k)
        return "break"

    def _add_first(self):
        if self.timer:                              # schneller Enter gedrückt, als die Liste gefiltert ist
            self.win.after_cancel(self.timer)
            self._list()
        if self.filter.get().strip():
            self._add_at(next((k for k, i in enumerate(self.choice) if i is not None), -1))

    def _add_at(self, k):
        if 0 <= k < len(self.choice) and self.choice[k] is not None:
            self.add(self.choice[k])

    def add(self, i):
        """Modifier übernehmen. Die Liste bleibt für weitere offen."""
        self.picks[i] = self.data.pick(i)
        self.picks[i].sure = i in self.target.sure
        if not self._fits():
            del self.picks[i]
            return self.say(t("Mehr Werte nimmt die Trade-Seite in einer Suche nicht an. Entferne erst einen Modifier."), True)
        self.say()
        self.changed()
        at = self.more.yview()[0] if not self.filter.get() else 0
        self.filter.delete(0, "end")
        self._fill()
        self.more.yview_moveto(at)
        self.win.update_idletasks()
        self._show_row(i)

    def _show_row(self, i):
        """Neue Zeile in den sichtbaren Teil der Tabelle holen."""
        y, need = self.inputs[i][0].winfo_y(), max(1, self.rows.winfo_reqheight())
        top = self.canvas.yview()[0] * need
        if not top <= y < top + self.canvas.winfo_height() - 24:
            self.canvas.yview_moveto(max(0, y - 24) / need)

    def remove(self, i):
        self.picks.pop(i, None)
        self.say()
        self.changed()
        self._fill()

    def _row(self, i, n):
        """Ein Modifier je Zeile: Text, Stufe, Mindestwert, möglicher Bereich, Pflicht und ✕ zum Entfernen."""
        pick, boxes, g = self.picks[i], [], self.rows
        own_rows = [p for p in pick.parts if not p.twin]
        name = label(g, self._text(i), TEXT, 9, wrap=360)
        name.grid(row=n, column=0, rowspan=len(own_rows), sticky="w", pady=2)
        gone = label(g, "✕", DIM, 10, cursor="hand2", padx=6)
        gone.grid(row=n, column=5, padx=(4, 0))
        gone.bind("<ButtonRelease-1>", lambda e: self.remove(i))
        made = self.inputs[i] = [name]

        def put(w, row, column, **k):
            made.append(w)
            w.grid(row=row, column=column, padx=(8, 0), pady=1, **k)
            return w
        numbered = [k for k, p in enumerate(pick.parts) if p.span]
        if numbered and pick.row[0] != 3 and len(pick.row[3]) > 1:
            k = numbered[0]
            span = lambda v: num(abs(v[0])) if v[0] == v[1] else "–".join(num(x) for x in sorted(map(abs, v)))
            tiers = put(ttk.Combobox(g, state="readonly", width=13, height=14,
                                     values=[t("Stufe egal")] + [f"T{j + 1}: {span(r[k + 1])}" for j, r in enumerate(pick.row[3])]), n, 1)
            tiers.current(0 if pick.tier is None else pick.tier + 1)

            def chosen(e):
                pick.auto = False
                pick.set_tier(tiers.current() - 1 if tiers.current() else None)
                self.changed()
                tiers.selection_clear()
                for p, b in boxes:
                    b.delete(0, "end")
                    b.insert(0, "" if p.least is None else num(p.least))
            tiers.bind("<<ComboboxSelected>>", chosen)
            for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                tiers.bind(ev, lambda e: self._wheel(e) or "break")            # Scrollen soll die Stufe nicht verstellen
        for r, p in enumerate(own_rows, n):
            if p.span:
                b = put(entry(g, 7), r, 2)
                low, high = self.data.possible(self.target, p)
                v = p.least if p.limit is not None or not pick.sure else low
                b.insert(0, "" if v is None else num(v))
                b.bind("<KeyRelease>", lambda e, p=p, b=b: self._value_typed(pick, p, b, e))
                b.bind("<Return>", lambda e: self.search())
                boxes.append((p, b))
                put(label(g, f"{num(low)} – {num(high)}" if low != high else num(low), DIM, 9), r, 3, sticky="w")
            if not pick.sure:                       # was jedes Exemplar hat, muss niemand verlangen
                must = tk.BooleanVar(value=p.must)
                c = put(check(g, "", must, lambda p=p, v=must: (setattr(p, "must", v.get()), setattr(pick, "auto", False), self.changed())), r, 4)
                c.var = must
        return len(own_rows)

    @staticmethod
    def _number(text):
        """-> Zahl, None ohne Eingabe. ValueError bei Unsinn"""
        text = text.strip().replace(",", ".").replace("−", "-")
        v = float(text) if text else None
        if v is not None and not abs(v) < 1e7:
            raise ValueError
        return v

    def _value_typed(self, pick, p, b, e):
        pick.auto = False
        old = p.limit
        self._typed_value(p, b, pick.sure)
        if p.limit != old:
            if pick.tier is not None:               # eigener Wert, die gewählte Stufe gilt nicht mehr
                pick.tier = None
                next(x for x in self.inputs[self.data.mods.index(pick.row)] if x.winfo_class() == "TCombobox").current(0)
            self.changed()

    def _typed_value(self, p, b, sure=False):
        try:
            p.least = self._number(b.get())
            if sure:
                p.narrow()
            b.bad = False
            b.config(fg=TEXT)
        except ValueError:
            b.bad = True
            b.config(fg=WARN)

    # ---------- Suche ----------
    def item(self):
        values = {p: self._number(e.get()) for p, e in self.props.items()}
        level = int(values.pop("gem", None) or 0)
        return finder.build(self.target, [self.picks[i] for i in self.picks], {p: v for p, v in values.items() if v is not None}, self.clean.get(), level)

    def _fits(self):
        try:
            it = self.item()
        except ValueError:
            return True
        return trade.Client.fits(it, it.mods)

    def _bad(self, w):
        return getattr(w, "bad", False) or any(self._bad(c) for c in w.winfo_children())

    def search(self, web=False):
        """web: nur den Link zur Trade-Seite öffnen, das kostet keine Prüfung."""
        if self.hits and self.list.winfo_ismapped():
            self._take()
        if not self.target:
            return self.say(t("Wähle zuerst ein Item oder eine Itemart."), True)
        try:
            if self._bad(self.rows):
                raise ValueError
            it = self.item()
        except ValueError:
            return self.say(t("Bitte nur Zahlen eingeben, z. B. 25 oder 7,5."), True)
        if not it.mods and not it.base:
            return self.say(t("Füge mindestens einen Modifier hinzu, sonst passt jedes Item dieser Art."), True)
        if not trade.Client.fits(it, it.mods):
            return self.say(t("Mehr Werte nimmt die Trade-Seite in einer Suche nicht an. Entferne erst einen Modifier."), True)
        if not self.app.parser or not self.app.client:
            return self.say(t("Daten werden noch geladen, bitte gleich noch einmal."), True)
        self.say()
        if web:
            return win.open_url(self.app.client.search_url(it, self.app.cfg["status"]))
        self.app.item = self.sent = it
        self.app.overlay.hide()
        self.result.show_item(it, None)
        self.app.search(exact=True)


class PriceList(Movable):
    """Preisliste: Ergebnis eines Bildschirm-Scans oder durchsuchbare Liste aller Kurse."""
    pos_key = "prices"

    def __init__(self, app):
        self.app, self.visible, self.game = app, False, None
        w = self.win = tk.Toplevel(app.root, bg=GOLD)
        w.withdraw()
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.bind("<Escape>", lambda e: self.hide())
        b = self.body = tk.Frame(w, bg=BG, padx=14, pady=10)
        b.pack(fill="both", expand=True, padx=1, pady=1)
        head = tk.Frame(b, bg=BG)
        head.pack(fill="x")
        close = label(head, "✕", DIM, 12, cursor="hand2")
        close.pack(side="right")
        close.bind("<ButtonRelease-1>", lambda e: self.hide())
        self.title = label(head, "", GOLD, 13, True)
        self.title.pack(anchor="w")
        self.movable(head, self.title)
        self.search = entry(b, 40)
        self.search.bind("<KeyRelease>", lambda e: self._filter())
        self.search.bind("<ButtonPress-1>", lambda e: self.search.focus_force())
        self.rows = tk.Frame(b, bg=BG)
        self.rows.pack(fill="x", pady=(8, 0))
        self.more = button(b, "", app.more_offers)
        self.info = label(b, "", DIM, 9, wrap=400)
        self.info.pack(anchor="w", pady=(8, 0))

    def hide(self):
        if self.visible:
            self.visible = False
            had_focus = win.foreground() == win.toplevel_hwnd(self.win.winfo_id())
            self.win.withdraw()
            if had_focus and self.game:
                win.focus(self.game)

    def in_use(self):
        return self.game is None                    # von Hand geöffnete Preisliste

    def loading(self):
        return self.app.looking

    def show_more(self):
        """Knopf für Belohnungen, deren Marktpreis noch nicht gesucht wurde."""
        self.more.pack_forget()
        n, old = (len(self.app.unpriced()), len(self.app.cheap())) if self.game and self.app.found[1] else (0, 0)
        if n or old:
            self.more.config(text=t("Suche Marktpreise …") if self.app.looking else t("Fehlende Preise suchen ({n})", n=n + old) if n
                             else t("Alte Preise neu laden ({n})", n=old))
            self.more.pack(fill="x", pady=(8, 0), before=self.info)

    def _fill(self, rows, prices, mark_best=False):
        # Kaum gehandelte Kurse sind Zufall und werden nur grün, wenn es nichts Verlässliches gibt.
        solid = [v * q for n, q, v in rows if v and not prices.is_thin(n)] or [v * q for _, q, v in rows if v]
        only_thin = all(prices.is_thin(n) for n, _, v in rows if v)
        top = max(solid, default=0) if mark_best else 0
        for c in self.rows.winfo_children():
            c.destroy()
        self.rows.config(height=1)
        self.rows.columnconfigure(0, weight=1)
        for i, (name, qty, value) in enumerate(rows):
            thin = bool(value) and prices.is_thin(name)
            best = bool(top and value and value * qty == top and (only_thin or not thin))
            hint = t("{p} / Stück", p=trade.fmt_ex(value, prices)) if value and qty > 1 else ""
            if thin:
                hint = t("kaum gehandelt")
            elif mark_best and name == self.app.searching:
                hint = t("wird gesucht …")
            elif value and name in prices.market and not prices.offer(name) and not prices.lookup(name)[1]:
                hours = int((time.time() - prices.market[name][0]) / 3600)
                hint = t("Preis von vor {n} h", n=hours) if hours < 48 else t("Preis von vor {n} Tagen", n=hours // 24)
            elif value and name in prices.market:
                hint = t("Marktangebot, Level unbekannt") if name in self.app.parser.gems else t("Marktangebot")
            elif not value and (near := prices.similar(name)):
                hint = f"{self.app.local_name(near[0])}: {trade.fmt_ex(near[1], prices)}"
            elif not value and prices.offer(name):
                hint = t("keine Angebote")
            elif not value and mark_best:
                hint = t("wartet") if self.app.looking else t("noch nicht gesucht")
            if not qty:                             # "Verisium Pile": wie viel darin ist, steht nicht da
                hint = t("pro Stück, Menge unbekannt")
            shown = self.app.local_name(name)
            label(self.rows, f"{qty}× {shown}" if qty > 1 else shown, GREEN if best else TEXT, 10, best).grid(
                row=i, column=0, sticky="w", padx=(0, 24))
            if hint:
                label(self.rows, hint, WARN if thin else DIM, 9).grid(row=i, column=1, sticky="e", padx=(0, 12))
            label(self.rows, ("≈ " if thin else "") + trade.fmt_ex(value * (qty or 1), prices) if value else t("kein Kurs"),
                  GREEN if best else GOLD if value and not thin else DIM, 10, True).grid(
                row=i, column=2, sticky="e")
            if value and mark_best:
                label(self.rows, "●", SURE[prices.confidence(name)][1], 9).grid(row=i, column=3, sticky="e", padx=(8, 0))

    def _show(self, x, y, area):
        self.win.update_idletasks()
        w, h = max(430, self.win.winfo_reqwidth()), self.win.winfo_reqheight()
        l, top, r, bottom = area
        x = max(l, min(x, r - w))
        if p := self.saved_pos():
            x, y = p
            top, bottom = win.monitor_area(x + 60, y + 20)
        self.win.geometry(f"+{x}+{max(top, min(y, bottom - h - 10))}")
        self.win.deiconify()
        self.win.lift()
        self.visible = True
        self.keep_game_active()

    def show_scan(self, found, prices, place, error="", note=""):
        rect, (cx, cy), self.game = place
        self.since = None
        if not self.visible:
            self.fade(1 if win.modifier_down(self.app.cfg["hotkey"]) else FADED)
        self.search.pack_forget()
        rows = (found or [])[:25]                   # gleiche Reihenfolge wie auf dem Bildschirm
        self.title.config(text=t("Belohnungen im Bild") if rows or error else t("Nichts erkannt"))
        self._fill(rows, prices, mark_best=True)
        self.show_more()
        self.info.config(text=error or note or (
            t("Punkt = Sicherheit: grün hoch, gelb mittel, rot niedrig. Ausrüstung und Uniques haben hier keinen Kurs.") if rows
            else t("Das Spiel hat kein Item kopiert, und im Bild stehen keine bekannten Belohnungen. Maus ruhig auf dem Item lassen und noch einmal drücken.")))
        self._show(cx + 40, cy - 60, rect)
        if win.foreground() != self.game:
            win.focus(self.game)

    def browse(self):
        self.game = None
        self.more.pack_forget()
        self.title.config(text=t("Preisliste"))
        self.search.pack(fill="x", pady=(8, 0), before=self.rows)
        self.search.delete(0, "end")
        r = self.app.root
        self._show(r.winfo_rootx() + 380, r.winfo_rooty() - 30, (0, 0, r.winfo_screenwidth(), r.winfo_screenheight()))
        self._filter()
        self.search.focus_force()

    def _filter(self):
        p = self.app.prices
        if not p:
            self.info.config(text=t("Kurse werden noch geladen."))
            return
        words = self.search.get().lower().split()
        hits = [(n, 1, p.data[i]) for n, i in list(p.ids.items()) if i in p.data and all(x in f"{n} {self.app.local_name(n)}".lower() for x in words)]
        hits.sort(key=lambda h: -h[2])
        self._fill(hits[:20], p)
        self.info.config(text=t("{n} Einträge, die 20 teuersten. Tippen zum Eingrenzen.", n=len(hits)) if len(hits) > 20
                         else t("{n} Einträge.", n=len(hits)))
