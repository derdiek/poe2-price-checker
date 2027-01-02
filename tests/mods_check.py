"""Jeder normale Modifier echter Angebote muss in der Auswahl seiner Itemart stehen, mit einem Wertebereich, der passt."""
import collections, json, re
from corpus_check import P, R, text
D = json.loads((R / "tools/mods.json").read_text("utf8")); C = {c[0]: c for c in D["classes"]}; M = D["mods"]; bad = []; n = 0
for x in json.loads((R / "tests/corpus.json").read_text("utf8")):
    it = x["item"]; base = it["baseType"]; cls = P.german.classes.get(base)
    if cls not in C or it.get("rarity") == "Unique": continue
    V = C[cls][4]; i = P.parse(text(it)); v = next((v for v in V if v[2] == base), None)
    if v is None and len(V) > 1:
        have = {m.prop for m in i.mods if m.kind == "prop"} & {"ar", "ev", "es"}; v = next((v for v in V if v[3] and set(v[3]) == have), V[0])
    for g in ("explicitMods", "desecratedMods", "fracturedMods", "enchantMods"):
        if g == "enchantMods" and (not it.get("corrupted") or cls == "Tablet"): continue
        w = v or V[0]; ids = {d for k in w[4] if (M[k][0] == 2) == (g == "enchantMods") for s in M[k][2] for d in s[2]}
        for m in it.get(g, []):
            h = m["hash"].split(".", 1)[1].split(".", 1)[1]; n += 1
            if not any(d.split(".", 1)[1].split("|")[0] == h for d in ids): bad.append((cls, w[0], g, m["description"][:80], [y.get("name") for y in m["mods"]]))
print(n, "Modifier echter Angebote, nicht in der Auswahl:", len(bad)); [print("  ", *b) for b in bad[:60]]

bad = []; n = 0
for x in json.loads((R / "tests/corpus.json").read_text("utf8")):
    it = x["item"]
    if it.get("rarity") != "Unique" or it.get("name") not in D["uniques"]: continue
    ids = {d.split(".", 1)[1].split("|")[0] for k in D["uniques"][it["name"]] for s in M[k][2] for d in s[2]}
    for m in it.get("explicitMods", []):
        n += 1
        if m["hash"].split(".", 1)[1].split(".", 1)[1].split("|")[0] not in ids: bad.append((it["name"], m["description"][:90]))
for x in json.loads((R / "tests/corpus.json").read_text("utf8")):      # was als fest gilt, muss jedes echte Exemplar haben
    it = x["item"]
    if it.get("rarity") != "Unique" or it.get("name") not in D["uniques"]: continue
    have = {m["hash"].split(".", 1)[1].split(".", 1)[1].split("|")[0] for g in ("explicitMods", "implicitMods", "desecratedMods", "mutatedMods") for m in it.get(g, [])}
    for k in D["uniques"][it["name"]]:
        if M[k][0] == 3 and k not in D["vary"].get(it["name"], []) and (M[k][3][0][1][0] or 0) > 0 and not {d.split(".", 1)[1].split("|")[0] for d in M[k][2][0][2]} & have: bad.append((it["name"], "fehlt", M[k][2][0][0]))
print(n, "Modifier echter Uniques, nicht in der Auswahl:", len(bad)); [print("  ", *b) for b in bad]
