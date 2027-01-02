"""Baut die Daten der Webversion aus den Stammdaten: python tools/build_web.py [Zielordner]
Zielordner: der Ordner price-checker der Webseite, sonst werden nur die Dateien in web/ erneuert."""
import hashlib, json, re, shutil, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent; W = R / "web"; SEED = R / "pricecheck" / "seed"
load = lambda n: json.loads((SEED / f"{n}.json").read_text("utf8"))
save = lambda n, d: (W / n).write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), "utf8")
stats = [[g["id"], e["id"], e["text"]] for g in load("stats")["result"] if g["id"] != "pseudo" for e in g["entries"]]
bases = list(dict.fromkeys(e["type"] for g in load("items")["result"] for e in g["entries"]))
save("data.json", {"leagues": [l["id"] for l in load("leagues")["result"]], "stats": stats, "bases": bases})
save("de.json", load("de"))
shutil.copy(R / "tools" / "mods.json", W / "mods.json")          # siehe build_mods.py
shutil.copy(R / "tools" / "names.json", W / "names.json")
print(len(stats), "Stats,", len(bases), "Basen,", [(p.name, p.stat().st_size // 1024) for p in W.glob("*.json")])
if len(sys.argv) > 1:
    out = Path(sys.argv[1])
    for lang, to in (("de", out / "web"), ("en", out.parent / "en" / "price-checker" / "web")):
        to.mkdir(parents=True, exist_ok=True)
        stamp = lambda m: f'{m[1]}?v={hashlib.sha256((W / m[2]).read_bytes()).hexdigest()[:8]}"'      # Browser laden Geändertes sofort neu
        html = re.sub(r'((?:href|src)="(?:[./\w-]*/)?(page\.css|page\.js|item\.js|link\.js))"', stamp, (W / f"index.{lang}.html").read_text("utf8"))
        (to / "index.html").write_text(html, "utf8", newline="\n")
    for f in ("item.js", "page.js", "link.js", "box.php", "page.css", "data.json", "de.json", "mods.json", "names.json"):
        shutil.copy(W / f, out / "web" / f)
    for f in ("favicon.ico", "apple-touch-icon.png", "icon.svg", "icon-small.svg"):      # aus build_icon.py
        shutil.copy(R / "assets" / f, out / f)
    print("kopiert nach", out / "web")
