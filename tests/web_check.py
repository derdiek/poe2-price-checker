"""Webversion: web/item.js muss bei jedem Testitem (englisch und deutsch) dasselbe lesen und dieselbe Suche bauen wie das Programm."""
import json, subprocess, sys, tempfile
from pathlib import Path
from corpus_check import P, R, text
from german_check import to_german
from pricecheck.trade import Client
NODE = r"""
const fs=require('fs'),W=process.argv[1],A=require(W+'/item.js'),D=n=>JSON.parse(fs.readFileSync(W+'/'+n,'utf8'));
const p=new A.Parser(D('data.json'));p.german=new A.German(D('de.json'));
const out=JSON.parse(fs.readFileSync(process.argv[2],'utf8')).map(t=>{try{const i=p.parse(t),s=A.preset(i,false),
 rows=s.use.map(m=>{const b=A.bound(m,.1);return{m,min:m.lower?null:b,max:m.lower?b:null,must:m.key}});
 return{base:i.base,name:i.name,cat:i.category,ilvl:i.ilvl,q:i.quality,cor:i.corrupted,gem:[i.gemLevel,i.gemSockets],unknown:i.unknown,
  mods:i.mods.map(m=>[m.text,m.kind,m.value,m.ids,m.tier,m.enabled,m.lower,m.minor,m.note,m.prop,m.key,m.fixed,m.shown]),query:A.buildQuery(i,rows,s.need,{})}}catch(e){return{error:e.stack}}});
fs.writeFileSync(process.argv[3],JSON.stringify(out));"""
texts = []
for r in json.loads((R / "tests/corpus.json").read_text("utf8")):
    t = text(r["item"]); texts += [t, to_german(t)[0]]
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
bad = 0
for t, g in zip(texts, got):
    w = py(t); diff = [k for k in w if k not in g or not same(w[k], g[k])]
    if diff:
        bad += 1
        if bad < 6: print(diff, w["base"], g.get("error", "")[:300]); [print("  tool", json.dumps(w[k], ensure_ascii=False)[:700], "\n  web ", json.dumps(g.get(k), ensure_ascii=False)[:700]) for k in diff[:2]]
print(f"Webversion: {len(texts)} Texte, {bad} abweichend"); sys.exit(bool(bad))
