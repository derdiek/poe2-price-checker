"""Ratenlimit mit nachgebauten Serverantworten, ohne echte Anfragen."""
import io, json, sys, tempfile, urllib.error
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); sys.stdout.reconfigure(encoding="utf8")
from pricecheck import trade
now = [1.8e9]; trade.time.time = lambda: now[0]; trade.time.sleep = lambda s: now.__setitem__(0, now[0] + s)
D = Path(tempfile.mkdtemp()); calls = []; answer = {}
def H(state, **k): return {"X-Rate-Limit-Rules": "Ip", "X-Rate-Limit-Ip": "5:10:60,15:60:300,30:300:1800", "X-Rate-Limit-Ip-State": state, **k}
def fake(url, body=None):
    calls.append(url)
    if answer.get("code") == 429: raise urllib.error.HTTPError(url, 429, "x", H("6:10:0,16:60:0,31:300:600", **answer["h"]), io.BytesIO(b"{}"))
    return ({"id": "a", "total": 9, "result": ["x"]} if "/search/" in url else {"result": [{"listing": {"price": {"amount": 1, "currency": "exalted"}}, "item": {"name": "N"}}]}), H("1:10:0,1:60:0,1:300:0")
trade._open = fake
def fails(c, q):
    n = len(calls)
    try: c._search(q)
    except trade.RateLimited as e: return e, len(calls) - n
    return None, len(calls) - n
c = trade.Client("X", trade.RateLimiter(D))
c._search({"a": 1})
answer.update(code=429, h={"Retry-After": "600"})
e, n = fails(c, {"a": 2}); assert e.server and 599 < e.until - now[0] < 601 and n == 1
c.limiter.penalize("search", 60); assert c.limiter.wait_time("search") > 599, "Sperre wurde verkürzt"
answer.clear()
e, n = fails(c, {"a": 3}); assert e and e.server and n == 0
c2 = trade.Client("X", trade.RateLimiter(D))                      # Neustart
now[0] += 100; e, n = fails(c2, {"a": 3}); assert e and e.server and n == 0 and 498 < e.until - now[0] < 501
assert c2.limiter.locks()[1]; assert c._search({"a": 1})["total"] == 9 and c.oldest, "Zwischenspeicher"
now[0] += 505; e, n = fails(c2, {"a": 3}); assert e is None and n == 1; assert c2.limiter.locks() is None
answer.update(code=429, h={}); e, n = fails(trade.Client("X", trade.RateLimiter()), {"b": 1}); assert e.until - now[0] >= 599    # nur Strafe im Stand
# eigene Pause: 29 Suchen in 5 min, auch über einen Neustart
answer.clear(); l = trade.RateLimiter(D); l.hits = {"search": [now[0] - 5] * 29}; l.rules = {"search": [(29, 300)]}; l.blocked = {}; l._save()
l = trade.RateLimiter(D)
try: l.acquire("search"); assert 0
except trade.RateLimited as e: assert not e.server and 290 < e.until - now[0] < 300
# "Jetzt versuchen": Seite antwortet früher, bzw. sperrt weiter
answer.update(code=429, h={"Retry-After": "600"}); p = trade.Client("X", trade.RateLimiter(D)); p.limiter.hits = {}; p.limiter.blocked = {}
fails(p, {"c": 1}); now[0] += 5; assert p.limiter.allow_probe() == 0
e, n = fails(p, {"c": 2}); assert e.server and n == 1; e, n = fails(p, {"c": 2}); assert e and n == 0      # nur ein Versuch
assert 0 < p.limiter.allow_probe() <= 60; now[0] += 61; answer.clear(); assert p.limiter.allow_probe() == 0
e, n = fails(p, {"c": 2}); assert e is None and n == 1; e, n = fails(p, {"c": 3}); assert e is None and n == 1 and p.limiter.locks() is None
for junk in ("", "[]", '{"hits":1}', '{"hits":{"s":["x"]},"rules":{},"blocked":{}}', '{"hits":{},"rules":{},"blocked":{"search":[9e12,true]}}'):
    (D/"limit.json").write_text(junk); assert trade.RateLimiter(D).wait_time("search") == 0
log = (D/"limit.log").read_text("utf8"); assert "SPERRE HTTP 429, Retry-After 600" in log and "wieder frei" in log and "vorsorgliche Pause" in log
print("Limit-Prüfung bestanden\n" + log)
