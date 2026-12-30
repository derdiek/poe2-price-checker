"""Deutscher Spielclient: überträgt die 130 echten Angebote ins Deutsche und vergleicht das Ergebnis mit dem englischen Item.
Die deutschen Texte sind nachgebaut (Modifier aus den Stammdaten), kein Original aus dem Spiel."""
import json, re, sys
from collections import Counter
from corpus_check import P, R, text
from pricecheck import german
G = german.German(); data = json.loads(german.SEED.read_text("utf8"))
back = {}
for de, en, neg, value in data["stats"]:
    if not neg and value is None and de.count("#") == en.count("#"): back.setdefault(german._key(en), []).append((de, en))
RAR = {v: k for k, v in german.RARITY.items()}; PR = {v: k for k, v in german.PROPS.items()}; FL = {v: k for k, v in german.FLAGS.items()}
LOW = {"increased": "reduced"}
def de_line(line):
    m = german.TAG.search(line); tag = m[0] if m else ""; line = line[:m.start()] if m else line
    for flip in (False, True):
        l = re.sub(r"\breduced\b", "increased", line) if flip else line
        for de, en in back.get(german._key(l), ()):
            num = re.findall(german.NUMBER, l); s = re.findall(rf"{german.NUMBER}|[+-]?#", en)
            if all(a.endswith("#") or float(a) == float(b) for a, b in zip(s, num)):
                it = iter(b for a, b in zip(s, num) if a.endswith("#")); out = re.sub(r"\+?#", lambda _: next(it), de)
                if flip: out = next((o for a, b in (("erhöht", "verringert"), ("vergrößert", "verkleinert"), ("vergrößert", "verringert"), ("erhöht", "reduziert"))
                                     if (o := re.sub(rf"{a}", b, out)) != out and G.stat(o)), out)
                return out + tag
def to_german(t):
    secs, out, miss = t.split("\n--------\n"), [], []
    head = secs[0].split("\n"); names = head[2:]
    base = next((b for b in P.bases_long if b in names[-1]), names[-1]); d = names[-1].replace(base, G.name(base))
    uni = {u[0]: k for k, v in G.uniques.items() for u in v}
    out.append(["Gegenstandsklasse: Egal", "Seltenheit: " + RAR[head[1][8:]]] + [uni.get(n, n) for n in names[:-1]] + [d])
    for s in secs[1:]:
        ls, new, i = s.split("\n"), [], 0
        while i < len(ls):
            l = ls[i]; k = l.split(":")[0]
            if l in FL: new.append(FL[l])
            elif k in PR and ":" in l and "{" not in l: new.append(PR[k] + l[len(k):])
            elif l.startswith("{"):
                kind = next((a for w, a in (("Fract", "Brüchiger "), ("Desec", "Entweihter "), ("Craft", "Angefertigter "), ("Impl", "Impliziter ")) if w in l), "")
                new.append("{ " + (kind + "Modifikator }" if "Impl" in l else kind + 'Präfix-Modifikator "X" (Rang: 1) — Leben }'))
            else:
                for n in range(min(5, len(ls) - i), 0, -1):
                    if r := de_line("\n".join(ls[i:i + n])): new.append(r); i += n - 1; break
                else: miss.append(l); new.append(l)
            i += 1
        out.append(new)
    return "\n--------\n".join("\n".join(s) for s in out), miss
if __name__ == "__main__":
    good, bad, miss = 0, Counter(), Counter()
    for r in json.loads((R / "tests/corpus.json").read_text("utf8")):
        t = text(r["item"]); d, ms = to_german(t); miss.update(ms)
        a, b = P.parse(t), P.parse(d)
        for f in ("rarity", "base", "category", "ilvl", "quality", "corrupted", "unidentified"):
            if getattr(a, f) != getattr(b, f): bad[f, getattr(a, f), getattr(b, f)] += 1
        if a.rarity == "Unique" and a.name != b.name: bad["name", a.name, b.name] += 1
        A = [(m.kind, tuple(m.ids), m.value, m.enabled, m.note) for m in a.mods]; B = [(m.kind, tuple(m.ids), m.value, m.enabled, m.note) for m in b.mods]
        for x in A:
            if x in B: good += 1
            else: bad["mod", str(x), str([m.text for m in a.mods if m.ids == list(x[1])]), str([y for y in B if y[1] == x[1]])] += 1
        bad.update(("zusätzlich", str(x)) for x in B if x not in A)
    T = "Gegenstandsklasse: Egal\r\nSeltenheit: {}\r\n{}\r\n--------\r\nQualität: +12% (augmented)\r\nAngriffe pro Sekunde: 1,55\r\nPhysischer Schaden: 1.020-2.040\r\n--------\r\nGegenstandsstufe: 80\r\n--------\r\n{}"
    club = next(n for n, c in G.classes.items() if c == "Two Hand Maces" and G.items.get(G.name(n)) == n); de = G.name(club)
    x = P.parse(T.format("Magisch", f"Knisternder {de} des Rohlings", "{ Präfix-Modifikator \"Knisternd\" (Rang: 3) — Schaden, Blitz }\r\n15(10-20)% erhöhte Angriffsgeschwindigkeit"))
    assert (x.base, x.rarity, x.category, x.ilvl, x.quality) == (club, "Magic", "weapon.twomace", 80, 12) and x.title.startswith("Knisternder"), x
    assert x.mods[0].prop == "pdps" and abs(x.mods[0].value - 1530 * 1.55 * 1.2 / 1.12) < .1 and x.mods[-1].tier == 3 and x.mods[-1].shown == "15% erhöhte Angriffsgeschwindigkeit", x.mods
    x = P.parse(T.format("Normal", f"{de} (hochwertig)", "")); assert x.base == club and x.rarity == "Normal"
    from pricecheck import scan, trade
    pr = trade.Prices("X", trade.reference("static")); wrong = []
    for n in pr.ids:
        d = G.name(n); x = P.parse(f"Gegenstandsklasse: Stapelbare Währung\nSeltenheit: Währung\n{d}\n--------\nStapelgröße: 1.234/5.000")
        if x.base != n: wrong.append((n, d, x.base))
        if scan.find_items([f"3x {d}"], pr.ids, G.items) != [(n, 3)]: wrong.append(("Scan", n, d, scan.find_items([f"3x {d}"], pr.ids, G.items)))
    assert trade.stack_size("Stapelgröße: 1.234/5.000") == 1234
    print("Währungsnamen", len(pr.ids), "abweichend", len(wrong), wrong[:6])
    print("richtig:", good, "falsch:", sum(bad.values()), "ohne deutsche Vorlage:", sum(miss.values()))
    for x, n in list(bad.most_common(25)) + list(miss.most_common(8)): print(n, x)
