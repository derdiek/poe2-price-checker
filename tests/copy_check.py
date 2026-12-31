"""Kopieren aus dem Spiel mit nachgebautem Spiel und nachgebauter Zwischenablage. Drückt keine echten Tasten."""
import sys, threading, time
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); sys.stdout.reconfigure(encoding="utf8")
from pricecheck import win
ITEM = "Gegenstandsklasse: Tafel\r\nSeltenheit: Magisch\r\nAbgrund-Tafel der Schätze\r\n--------\r\nGegenstandsstufe: 80"
class Game:
    """Reagiert ab dem n-ten Kopierbefehl, nach delay Sekunden; plain_only: nur auf Strg+C."""
    def __init__(self, nth=1, delay=.03, plain_only=False, alt=False, text=ITEM):
        self.clip, self.seq, self.n, self.sent, self.down = "vorher", 1, 0, [], {0x12} if alt else set()
        self.nth, self.delay, self.plain_only, self.text, self.alt = nth, delay, plain_only, text, alt
        win.get_clipboard = lambda: self.clip; win.set_clipboard = self.put; win._send = self.send
        win.key_down = lambda vk: vk in self.down; win.u32 = self
    alt_up = 0; slow_alt = 0; alt_down = 0; stuck = False
    def GetClipboardSequenceNumber(self): return self.seq
    def put(self, t): self.clip = t; self.seq += 1
    def send(self, keys):
        for vk, up in keys:
            (self.down.discard if up else self.down.add)(vk)
            if vk == 0x12:
                if up: self.stuck = self.stuck or bool(self.alt_down) and time.time() - self.alt_down < .034; self.alt_up, self.alt_down = time.time(), 0
                elif not self.alt: self.alt_down = time.time()
            if vk == 0x43 and not up:
                self.n += 1; self.sent.append("Strg+Alt+C" if 0x12 in self.down else "Strg+C")
                if self.n >= self.nth and not (self.plain_only and (0x12 in self.down or time.time() - self.alt_up < self.slow_alt)) and self.text: threading.Timer(self.delay, self.put, [self.text]).start()
def run(game, **k):
    log, slow, t = [], [], time.time(); r = win.copy_item(on_slow=lambda: slow.append(1), log=log.append, **k); dt = time.time() - t
    assert game.down == ({0x12} if game.alt else set()), ("Taste hängt", game.down)
    assert not game.stuck, "Alt zu kurz gedrückt, das Spiel hält es für gehalten"
    return r == ITEM, round(dt, 1), len(slow), log
g = Game(); r = run(g); assert r[0] and r[1] <= .2 and r[2] == 0 and not r[3] and g.sent == ["Strg+Alt+C"] and g.clip == "vorher", (r, g.sent)
g = Game(nth=2); r = run(g); assert r[0] and r[1] < .5 and "erst nach" in r[3][0], (r, g.sent)
g = Game(delay=.8); r = run(g); assert r[0] and r[1] <= .9, r
g = Game(plain_only=True); r = run(g); assert r[0] and g.sent[-1] == "Strg+C", (r, g.sent)
g = Game(nth=2, alt=True); r = run(g); assert r[0] and g.sent == ["Strg+Alt+C", "Strg+C"], (r, g.sent)
g = Game(plain_only=True, alt=True); r = run(g); assert r[0] and g.sent == ["Strg+Alt+C", "Strg+C"] and r[1] <= .35 and r[2] == 0 and "mit Strg+C, gehalten: alt" in r[3][0], (r, g.sent)     # Alt bleibt danach gedrückt, prüft run
for wait, tries in ((.06, 2), (.15, 4)):          # Inspect-Fenster braucht Zeit zum Schließen
    g = Game(plain_only=True, alt=True); g.slow_alt = wait; r = run(g); assert r[0] and len(g.sent) == tries and 0x12 in g.down, (wait, r, g.sent)
g = Game(text=None); r = run(g); assert not r[0] and 1.3 < r[1] < 1.6 and r[2] == 1 and "unverändert" in r[3][0], r
g = Game(text="kein Item"); r = run(g); assert not r[0] and "ohne Item-Text" in r[3][0], r
g = Game(text=None); stop = threading.Event(); threading.Timer(.5, stop.set).start(); r = run(g, stop=stop); assert not r[0] and r[1] <= .6 and "Namen im Bild" in r[3][0], r
print("Kopier-Prüfung bestanden")
