"""GeForce Now: Items, die in der Websuche eingefügt werden, bei derdiek.de abholen. Nur wenn es eingeschaltet ist."""
import http.client
import json
import re
import secrets
import ssl
import threading
import time

LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"      # ohne 0/O und 1/I/L
HOST, PATH = "derdiek.de", "/poe2/price-checker/web/"
FAST, SLOW, ACTIVE = 1, 3, 600          # nach 10 Minuten ohne Item seltener fragen
ITEM = re.compile(r"\s*(Item Class|Gegenstandsklasse): ")


def new_code():
    return "".join(secrets.choice(LETTERS) for _ in range(8))


def valid(code):
    return isinstance(code, str) and len(code) == 8 and all(c in LETTERS for c in code)


def shown(code):
    return f"{code[:4]}-{code[4:]}"


def address(code, lang):
    """Item-Suche im Browser, mit code auch verbunden. Nach # geht nichts an den Server."""
    return f"https://{HOST}{PATH if lang == 'de' else '/poe2/en/price-checker/web/'}" + (f"#{code}" if code else "")


class Link(threading.Thread):
    """on_item(text) bei jedem eingefügten Item, on_state(ok) bei Wechsel der Verbindung. Beides läuft in diesem Thread."""

    def __init__(self, code, on_item, on_state, connect=None):
        super().__init__(daemon=True)
        self.code, self.on_item, self.on_state = code, on_item, on_state
        self.connect = connect or (lambda: http.client.HTTPSConnection(HOST, timeout=10, context=ssl.create_default_context()))
        self.ended = threading.Event()

    def stop(self):
        self.ended.set()

    def _ask(self, con):
        con.request("POST", PATH + "box.php", json.dumps({"code": self.code, "get": 1}),
                    {"Content-Type": "application/json", "User-Agent": "PoE2PriceChecker"})
        r = con.getresponse()
        data = r.read(50_000)
        if r.status != 200:
            raise OSError(r.status)
        text = json.loads(data).get("text")
        return text if isinstance(text, str) and ITEM.match(text) else None

    def run(self):
        con, state, fails, last = None, None, 0, time.monotonic()
        while not self.ended.is_set():
            try:
                con = con or self.connect()         # eine Verbindung für alle Nachfragen
                text = self._ask(con)
                ok, fails = True, 0
            except (OSError, http.client.HTTPException, ValueError, AttributeError):
                if con:
                    con.close()
                con, text, fails = None, None, fails + 1
                ok = state if fails == 1 else False         # der Server schließt ruhende Verbindungen, einmal zählt nicht
            if self.ended.is_set():
                break
            if ok is not None and ok != state:
                state = ok
                self.on_state(ok)
            if text:
                last = time.monotonic()
                self.on_item(text)
            wait = FAST if time.monotonic() - last < ACTIVE else SLOW
            self.ended.wait(wait if fails < 2 else min(60, 5 * fails))
        if con:
            con.close()
