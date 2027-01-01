"""Update ohne Netz: Antwort prüfen, Download prüfen, exe ersetzen und bei Fehlern zurückholen. Versionsangaben müssen übereinstimmen."""
import hashlib, io, json, re, sys, tempfile, zipfile
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); sys.stdout.reconfigure(encoding="utf8")
from pricecheck import update as u
V = u.VERSION
for f, want in (("build.bat", f"{V}"), ("version.txt", f"'FileVersion','{V}'"), ("version.txt", "(" + V.replace(".", ",") + ",0)"), ("ANLEITUNG.txt", V), ("GUIDE.txt", V)):
    assert want in (R / f).read_text("utf8"), (f, want)
news = json.loads((R / "news.json").read_text("utf8"))
assert news[0]["version"] == V and all(len(n["de"]) == len(n["en"]) > 0 and max(map(len, n["de"] + n["en"])) <= 200 for n in news)
assert [u.number(n["version"]) for n in news] == sorted((u.number(n["version"]) for n in news), reverse=True)
def pack(exe=b"MZ neu", names=("PoE2PriceChecker.exe", "GUIDE.txt")):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z: [z.writestr(n, exe) for n in names]
    return b.getvalue()
class Answer(io.BytesIO):
    def __init__(s, data, url): super().__init__(data); s.url = url
    def geturl(s): return s.url
served = {}
class Opener:
    def open(s, req, timeout):
        assert req.full_url.startswith(u.SITE) and dict(req.header_items()) == {"User-agent": "PoE2PriceChecker"}
        return Answer(served["json" if "update.php" in req.full_url else "zip"], served.get("url", req.full_url))
u.trade._opener = Opener()
def offer(version="99.0", data=None, **k):
    data = data or pack(); served.update(zip=data)
    served["json"] = json.dumps({"version": version, "file": f"PoE2PriceChecker-{version}.zip", "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                                 "notes": [{"version": version, "de": ["neu"], "en": ["new"]}, {"version": "0.1", "de": ["alt"], "en": ["old"]}], **k}).encode()
def fails(code, f, *a):
    try: f(*a)
    except u.UpdateError as e: assert str(e) == code, e
    else: raise AssertionError("kein Fehler: " + code)
offer(); i = u.check(); assert i["new"] and [n[0] for n in i["notes"]] == ["99.0"] and u.download(i) == b"MZ neu"
offer(V); assert not u.check()["new"]; offer("0.9.9"); assert not u.check()["new"]                      # 0.9.9 ist älter als 0.9.45
offer(file="../x.zip"); fails("damaged", u.check); offer("1.0/../x"); fails("damaged", u.check); offer(sha256="0"); fails("damaged", u.check)
offer(); i = u.check(); served["zip"] = pack(b"MZ bad"); fails("damaged", u.download, i)
offer(); i = u.check(); served["zip"] += b"x"; fails("damaged", u.download, i); served["zip"] = served["zip"][:50]; fails("damaged", u.download, i)
for data in (pack(b"PK"), pack(names=("a.exe", "b.exe")), pack(names=("a.txt",)), b"kein zip"): offer(data=data); fails("damaged", u.download, u.check())
offer(); served["url"] = "https://example.com/x"; fails("damaged", u.check); del served["url"]
with tempfile.TemporaryDirectory() as d:
    e = Path(d) / "Preis Tool.exe"; ls = lambda: {p.name: p.read_bytes() for p in Path(d).iterdir()}
    e.write_bytes(b"alt"); u.install(b"neu", e, lambda p: None); assert ls() == {"Preis Tool.exe": b"neu", "Preis Tool.old.exe": b"alt"}, ls()
    u.clean_up(e).join(5); assert ls() == {"Preis Tool.exe": b"neu"}, ls()
    def broken(p): raise u.UpdateError("start")
    fails("start", u.install, b"kaputt", e, broken); assert ls() == {"Preis Tool.exe": b"neu"}, ls()
    fails("folder", u.install, b"x", Path(d) / "fehlt" / "a.exe"); assert ls() == {"Preis Tool.exe": b"neu"}
print("Update-Prüfung bestanden, Version", V)
