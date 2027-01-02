"""Linux-Version: Die Zwischenablage meldet jede neue Kopie genau einmal. Läuft auf jedem System."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.stdout.reconfigure(encoding="utf8")
from pricecheck.linux import Clipboard
box = {"s": "1", "t": "alt"}
c = Clipboard(0, lambda: box["s"], lambda: box["t"])
def copy(stamp, text, now): box.update(s=stamp, t=text); return c.fresh(now)
assert c.fresh(1) is None                                   # was beim Start da war, zählt nicht
assert copy("2", "Item A", 10) == "Item A" and c.fresh(10.5) is None
assert copy("3", "Item A", 11) is None                      # Zwischenablage-Verwaltung kopiert nach
assert copy("4", "Item A", 20) == "Item A"                  # dasselbe Item später noch einmal
assert copy("5", "Item B", 20.5) == "Item B" and copy("6", None, 21) is None and copy("7", "Item C", 22) == "Item C"
box.update(s=None, t="alt"); c = Clipboard(0, lambda: None, lambda: box["t"])      # ohne Zeitstempel zählt nur neuer Text
assert c.fresh(1) is None; box["t"] = "Item A"; assert c.fresh(2) == "Item A" and c.fresh(50) is None
print("Zwischenablage-Prüfung bestanden")
