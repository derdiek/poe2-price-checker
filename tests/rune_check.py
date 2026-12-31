"""Runen und andere stapelbare Items: jeder Name mit Kurs muss aus dem kopierten Text erkannt werden, Deutsch und Englisch."""
import sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R), str(R / "tests")]; sys.stdout.reconfigure(encoding="utf8")
from corpus_check import P, trade
T = "Item Class: Augment\r\nRarity: Currency\r\n{}\r\n--------\r\nStack Size: 1/10\r\nRune\r\nLimited to: 1\r\n--------\r\nRequires: Level 30\r\n--------\r\nShields: 8% increased Attack Speed if you have Blocked Recently"
D = "Gegenstandsklasse: Verstärkung\r\nSeltenheit: Währung\r\n{}\r\n--------\r\nStapelgröße: 1/10\r\nRune\r\n--------\r\nBenötigt: Stufe 30"
names = {e["text"] for g in trade.reference("static")["result"] for e in g["entries"] if e["id"] != "sep" and "Rune" in e["text"]}
bad = [n for n in names if P.parse(T.format(n)).base != n]
de = {k: v for k, v in P.german.items.items() if v in names}
bad += [k for k, v in de.items() if P.parse(D.format(k)).base != v]
print("Runen-Prüfung:", len(names), "englisch,", len(de), "deutsch, falsch:", bad); assert not bad and len(names) > 50
