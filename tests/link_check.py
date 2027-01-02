"""GeForce Now: Einfügeseite (web/box.php) und Abholer (pricecheck/link.py) zusammen, samt falscher Eingaben. Braucht PHP."""
import http.client, json, os, shutil, socket, subprocess, sys, tempfile, time
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); sys.stdout.reconfigure(encoding="utf8")
from pricecheck import link, win
assert all(link.valid(link.new_code()) for _ in range(500)) and not any(map(link.valid, ("", None, "ABCD-234", "ABCDEFG0", "abcdefgh", "ABCDEFGHJ")))
assert win.cloud_title("Path of Exile 2 on GeForce NOW") and not win.cloud_title("Path of Exile 2") and not win.cloud_title("GeForce NOW")
php = shutil.which("php") or "C:/xampp/php/php.exe"
if not os.path.exists(php): sys.exit("PHP fehlt, Serverteil nicht geprüft")
with tempfile.TemporaryDirectory() as d:
    (Path(d) / "poe2/price-checker/web").mkdir(parents=True); box = Path(d) / "poe2/price-checker/web"; shutil.copy(R / "web/box.php", box)
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    p = subprocess.Popen([php, "-S", f"127.0.0.1:{port}", "-t", d], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    con = lambda: http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    def ask(data, method="POST"):
        c = con(); c.request(method, link.PATH + "box.php", data if isinstance(data, (str, bytes)) else json.dumps(data)); r = c.getresponse(); t = r.read(); return r.status, json.loads(t)
    try:
        for _ in range(50):
            try: ask({}); break
            except OSError: time.sleep(.1)
        A, B = "ABCDEFGH", "ABCDEFGJ"; item = "Item Class: Rings\nRarity: Rare\nÄther <b>\nGold Ring"
        assert ask("", "GET")[0] == 405
        for bad in ("", "x", "[]", {"code": "../../x"}, {"code": A + "\n"}, {"code": [A]}, {"code": "ABCDEFG0"}): assert ask(bad)[0] == 400, bad
        assert ask("x" * 13000)[0] == 400
        assert ask({"code": A, "text": item}) == (200, {"ok": False, "error": "offline"}) and not list((box / "faecher").glob("*.php"))      # ohne Programm wird nichts gespeichert
        assert ask({"code": A, "get": 1}) == (200, {"ok": True}) and ask({"code": A}) == (200, {"ok": True})
        for bad in ("Hallo", ["x"], 5, "Item Class: " + "x" * 8100): assert ask({"code": A, "text": bad})[1]["error"] == "item", bad
        assert ask({"code": A, "text": item})[1]["ok"]
        assert "text" not in ask({"code": B, "get": 1})[1]                                         # fremder Code sieht nichts
        assert ask({"code": A, "get": 1})[1]["text"] == item and "text" not in ask({"code": A, "get": 1})[1]      # genau einmal
        files = list((box / "faecher").glob("*.php")); assert len(files) == 2 and not any(A in f.name or "Ring" in f.read_text("utf8") for f in files)
        ask({"code": A, "text": item}); f = next(f for f in files if "Ring" in f.read_text("utf8"))
        c = con(); c.request("GET", link.PATH + "faecher/" + f.name); assert c.getresponse().read() == b""          # direkt aufgerufen kommt nichts
        f.write_text("<?php exit; ?>\n" + json.dumps({"seen": time.time() // 1 - 20, "text": item, "at": time.time() // 1 - 40}), "utf8")
        assert ask({"code": A})[1]["error"] == "offline" and "Ring" not in f.read_text("utf8")                    # Programm weg: Text gelöscht
        got, states = [], []; l = link.Link(B, got.append, states.append, con); l.start(); end = time.time() + 5
        while not states and time.time() < end: time.sleep(.05)
        t0 = time.time(); assert ask({"code": B, "text": item})[1]["ok"]
        while not got and time.time() < end + 5: time.sleep(.02)
        took = time.time() - t0; assert got == [item] and states == [True] and took < 1.6, (got, states, took)
        l.stop(); l.join(3); assert not l.is_alive()
        print(f"Einfügeseite und Abholer bestanden, Item nach {took:.1f} s beim Programm")
    finally: p.terminate(); p.wait()
bad = []; l = link.Link("ABCDEFGH", bad.append, bad.append, lambda: http.client.HTTPConnection("127.0.0.1", 9, timeout=.5)); link.FAST = .05; l.start(); time.sleep(6); l.stop(); l.join(3)
assert bad == [False], bad; print("Ohne Server: Meldung statt Absturz")
