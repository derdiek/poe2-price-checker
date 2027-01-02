"""Hinweis auf Strg+Alt+C: nur bei selbst kopierten Items ohne Stufen und Wertebereiche."""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.stdout.reconfigure(encoding="utf8")
from corpus_check import json, R, text
from pricecheck import app, i18n
from pricecheck.item import Parser
from pricecheck import trade
a = app.App(hotkeys=False); a.parser = Parser(trade.reference("stats"), trade.reference("items")); a.search = lambda *x, **k: None
full = text(next(x["item"] for x in json.loads((R/"tests/corpus.json").read_text("utf8")) if x["item"]["rarity"] == "Rare"))
plain = re.sub(r"(?m)^\{ .*\n", "", full); place = ((0, 0, 1920, 1080), (900, 900), 1)
tip = lambda: any("Strg+Alt+C" in str(w.cget("text")) or "Ctrl+Alt+C" in str(w.cget("text")) for w in a.overlay.mods.winfo_children() if w.winfo_class() == "Label")
for what, args, want in (("Zwischenablage", (plain, None), True), ("Webseite", (plain, place, True), True), ("mit Details", (full, None), False),
                         ("Taste im Spiel", (plain, place), False), ("Währung", ("Item Class: Stackable Currency\nRarity: Currency\nDivine Orb\n--------\nStack Size: 1/10", None), False)):
    a.item = None; a.check_text(*args); assert a.item and tip() == want, what
a.root.destroy(); print("Hinweis-Prüfung bestanden")
