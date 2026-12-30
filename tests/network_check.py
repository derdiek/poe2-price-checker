"""Langsames oder halb kaputtes Netz: Verbindungsaufbau, Reihenfolge der Prüfungen, Kurse im Hintergrund. Ohne Anfragen an die Trade-Seite."""
import socket, sys, tempfile, threading, time
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); sys.stdout.reconfigure(encoding="utf8")
from pricecheck import trade
srv = socket.create_server(("127.0.0.1", 0)); port = srv.getsockname()[1]; real = socket.getaddrinfo
A = lambda fam, ip: (fam, socket.SOCK_STREAM, 6, "", (ip, port) if fam == socket.AF_INET else (ip, port, 0, 0))
trade.CONNECT = 1
def connect(*found):
    socket.getaddrinfo = lambda *a, **k: list(found); t = time.monotonic()
    try: s = trade._connect(("x", port), 7); assert s.gettimeout() == 7; s.close(); return time.monotonic() - t
    finally: socket.getaddrinfo = real
dead6, dead4, good = A(socket.AF_INET6, "100::1"), A(socket.AF_INET, "192.0.2.1"), A(socket.AF_INET, "127.0.0.1")
assert connect(dead6, dead6, good) < .5, "IPv6 darf IPv4 nicht aufhalten"
assert connect(dead4, good) < 1.6
try: connect(dead4); raise SystemExit("kein Fehler ohne Verbindung")
except OSError: pass

lock, order = trade.NewestFirst(), []
def job(n):
    with lock: order.append(n); time.sleep(.15)
for n in range(4): threading.Thread(target=job, args=(n,)).start(); time.sleep(.03)
time.sleep(1); assert order == [0, 3, 2, 1], order

trade.CACHE = Path(tempfile.mkdtemp()); n = [0]; gate = threading.Event()
def slow(url, body=None): n[0] += 1; gate.wait(5); raise OSError("weg")
trade._open = slow; p = trade.Prices("X", {"result": []}); t = time.monotonic()
assert p.ready(.3) is False and time.monotonic() - t < .6, "Prüfung wartet auf poe.ninja"
gate.set(); time.sleep(.5); assert n[0] == len(p.TYPES); t = time.monotonic(); p.ready(3); assert time.monotonic() - t < .1 and n[0] == len(p.TYPES), "kein Dauerfeuer nach Ausfall"
print("Netz-Prüfung bestanden")
