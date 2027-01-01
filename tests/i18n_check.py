"""Jeder t("...")-Text braucht eine Übersetzung mit denselben Platzhaltern; deutsche Texte ohne t() werden gemeldet."""
import ast, re, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); sys.stdout.reconfigure(encoding="utf8")
from pricecheck.i18n import EN
from pricecheck import app, item
bad = []; used = set()
for f in [R/"main.pyw", *(f for f in (R/"pricecheck").glob("*.py") if f.name != "german.py")]:
    if f.name == "i18n.py": continue
    tree = ast.parse(f.read_text("utf8")); inside = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", "")) in ("t", "tr") and n.args and isinstance(n.args[0], ast.Constant):
            s = n.args[0].value; used.add(s); inside.add(id(n.args[0]))
            if s not in EN: bad.append((f.name, n.lineno, "fehlt", s))
            elif set(re.findall(r"{(\w+)}", s)) != {k.arg for k in n.keywords}: bad.append((f.name, n.lineno, "Platzhalter", s))
    docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr)}
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in inside | docs and n.value not in EN and re.search(r"[äöüßÄÖÜ]| (der|die|das|ist|nicht|kein|und) ", n.value): bad.append((f.name, n.lineno, "ohne t()", n.value))
bad += [("EN", 0, "Platzhalter", k) for k, v in EN.items() if set(re.findall(r"{\w+}", k)) != set(re.findall(r"{\w+}", v))]
late = [*app.STATUS, *(v[0] for v in app.VERDICT.values()), *(v[0] for v in app.SURE.values()), *app.UPDATE_ERROR.values(), *item.PROP_LABEL.values()]
bad += [("spät", 0, "fehlt", s) for s in late if s not in EN and s not in ("Runic Ward", "Spirit")]
print(len(used), "Texte,", "Probleme:", bad)
