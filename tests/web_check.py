"""Webversion: web/item.js muss bei jedem Testitem (englisch und deutsch) dasselbe lesen und dieselbe Suche bauen wie das Programm."""
import json, subprocess, sys, tempfile
from pathlib import Path
from corpus_check import P, R, text
from german_check import to_german
from pricecheck.trade import DEFENCE, DPS, NEAR, Client
NODE = r"""
const fs=require('fs'),W=process.argv[1],A=require(W+'/item.js'),D=n=>JSON.parse(fs.readFileSync(W+'/'+n,'utf8'));
const p=new A.Parser(D('data.json'));p.german=new A.German(D('de.json'));
const out=JSON.parse(fs.readFileSync(process.argv[2],'utf8')).map(t=>{try{const i=p.parse(t),s=A.preset(i,false),
 rows=s.use.map(m=>{const b=A.bound(m,.1);return{m,min:m.lower?null:b,max:m.lower?b:null,must:m.key}});
 return{base:i.base,name:i.name,cat:i.category,ilvl:i.ilvl,q:i.quality,cor:i.corrupted,gem:[i.gemLevel,i.gemSockets],unknown:i.unknown,
  mods:i.mods.map(m=>[m.text,m.kind,m.value,m.ids,m.tier,m.enabled,m.lower,m.minor,m.note,m.prop,m.key,m.fixed,m.shown]),query:A.buildQuery(i,rows,s.need,{}),near:(n=>n&&{query:A.buildQuery(i,n.rows,n.need,{}),need:n.need,was:s.need,free:n.free})(A.similar(i,rows,s.need))}}catch(e){return{error:e.stack}}});
fs.writeFileSync(process.argv[3],JSON.stringify(out));"""
texts = []
for r in json.loads((R / "tests/corpus.json").read_text("utf8")):
    t = text(r["item"]); texts += [t, to_german(t)[0]]
from affinity_check import ITEMS
from range_check import ITEMS as RANGES
texts += ITEMS + RANGES
def py(t):
    i = P.parse(t); steps, start = Client.plan(Client.__new__(Client), i); mods, need, _ = steps[start]
    return dict(base=i.base, name=i.name, cat=i.category, ilvl=i.ilvl, q=i.quality, cor=i.corrupted, gem=[i.gem_level or 0, i.gem_sockets or 0], unknown=i.unknown,
        mods=[[m.text, m.kind, m.value, m.ids, m.tier, m.enabled, m.lower_better, m.minor, m.note, m.prop, m.key, m.fixed, m.shown] for m in i.mods],
        query=Client.build_query(None, i, mods, need, 0.1, {}))
def same(a, b):
    if isinstance(a, bool) or isinstance(b, bool) or a in (None, "") or b in (None, ""): return (a or "") == (b or "")
    if isinstance(a, (int, float)) and isinstance(b, (int, float)): return abs(a - b) < 0.11
    if isinstance(a, (list, tuple)): return len(a) == len(b) and all(map(same, a, b))
    if isinstance(a, dict): return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    return a == b
with tempfile.TemporaryDirectory() as d:
    a, b = Path(d) / "in.json", Path(d) / "out.json"; a.write_text(json.dumps(texts), "utf8")
    subprocess.run(["node", "-e", NODE, str(R / "web").replace("\\", "/"), str(a), str(b)], check=True)
    got = json.loads(b.read_text("utf8"))
bad = near = 0
for t, g in zip(texts, got):                       # „Ähnliche Werte“: gleiche Obergrenze wie im Programm
    i = P.parse(t); steps, start = Client.plan(Client.__new__(Client), i); mods = steps[start][0]; n = g["near"]
    main = None if i.rarity == "Unique" else max((m for m in mods if m.prop in DPS + DEFENCE and m.value), key=lambda m: m.value, default=None)
    assert bool(n) == bool(main), (i.title, n)
    if n:
        near += 1; assert n["need"] <= max(1, n["was"] - 1) and (n["need"] >= 1 or not n["free"]), n
        w = Client.build_query(None, i, mods, n["need"] + len([m for m in mods if m.key]), .1, {}, (main.prop, round(main.value * NEAR, 1)))
        tops = [q["filters"]["equipment_filters"]["filters"][main.prop].pop("max") for q in (w, n["query"])]
        assert abs(tops[0] - tops[1]) < .11 * NEAR + .11, (i.title, tops)          # die DPS selbst darf um 0,1 abweichen
        assert same(w, n["query"]), (i.title, w, n["query"])
assert near >= 60, near
for t, g in zip(texts, got):
    w = py(t); diff = [k for k in w if k not in g or not same(w[k], g[k])]
    if diff:
        bad += 1
        if bad < 6: print(diff, w["base"], g.get("error", "")[:300]); [print("  tool", json.dumps(w[k], ensure_ascii=False)[:700], "\n  web ", json.dumps(g.get(k), ensure_ascii=False)[:700]) for k in diff[:2]]
print(f"Webversion: {len(texts)} Texte, {bad} abweichend, {near}-mal ähnliche Werte"); sys.exit(bool(bad))
