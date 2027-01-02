"""Anfragen an die PoE2-Trade-Seite und poe.ninja, inklusive Ratenlimit und Suchstrategie."""
import http.client
import json
import re
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from . import compare
from .i18n import decimal, t as tr
from .paths import DATA

BASE = "https://www.pathofexile.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) poe2-pricecheck/1.0"
NINJA = "https://poe.ninja/poe2/api/economy/exchange/current/overview"
CACHE = DATA / "cache"
SEED = Path(__file__).with_name("seed")
MANY = 60            # ab so vielen Treffern lohnt eine strengere Suche
ENOUGH = 3           # ab so vielen Treffern wird nicht weiter gelockert, jede Suche zählt gegen das Limit
DPS = "dps", "pdps", "edps"
DEFENCE = "ar", "ev", "es", "ward"
NEAR = 1.35          # Items mit mehr als dem 1,35-Fachen der eigenen DPS oder Abwehr gelten nicht mehr als vergleichbar
MEMO = 900           # so lange gilt eine Antwort der Trade-Seite, das Ergebnis ist dann als gespeichert gekennzeichnet
SHARED = (28, 300)   # Suchen und Abrufe zusammen: gesperrt wurde einmal nach rund 32 in 5 min, ohne dass ein Einzellimit voll war
CONNECT, ANSWER = 4, 15     # Sekunden für Verbindung (je Adresse) und Antwort
SLOW = 5             # langsamere Antworten landen im Protokoll
MAX_WAIT = 65        # so lange wartet das Tool still; darüber gibt es eine Meldung


class TradeError(Exception):
    pass


class RateLimited(TradeError):
    """Limit der Trade-Seite erreicht; until ist der Zeitpunkt, ab dem es weitergeht."""

    def __init__(self, seconds, server=True):
        self.server = server                    # False: eigene Pause, damit der Server nicht sperrt
        super().__init__(tr("Anfragelimit der Trade-Seite erreicht. Wieder frei in {t}.", t=fmt_wait(seconds)))
        self.until = time.time() + seconds


class TooComplex(TradeError):
    """Ohne Anmeldung erlaubt die Trade-Seite nur Suchen bis zu einem bestimmten Umfang."""


class RateLimiter:
    """Hält die Grenzen ein, die der Server in seinen Antworten nennt.
    Mit folder überstehen Zähler und Sperren einen Neustart, und jede Sperre landet in limit.log (ohne Item-Daten)."""
    KEEP = 21600

    def __init__(self, folder=None):
        self.hits, self.rules = {}, {}
        self.blocked = {}                       # Bereich -> [bis, vom Server?]
        self.probe, self.last_probe = set(), 0  # Bereiche, in denen eine Anfrage trotz Sperre erlaubt ist
        self.locked = set()                     # Bereiche, deren Ende noch ins Log soll
        self.file = folder / "limit.json" if folder else None
        self.logfile = folder / "limit.log" if folder else None
        self._load()

    def _load(self):
        if not self.file:
            return
        try:
            d, now = json.loads(self.file.read_text("utf8")), time.time()
            hits = {p: sorted(float(t) for t in v if now - self.KEEP < t <= now) for p, v in d["hits"].items()}
            rules = {p: [(int(a), int(b)) for a, b in v] for p, v in d["rules"].items()}
            blocked = {p: [float(u), bool(s)] for p, (u, s) in d["blocked"].items() if now < u < now + self.KEEP}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return
        self.hits, self.rules, self.blocked = hits, rules, blocked
        self.locked = {p for p, (_, server) in blocked.items() if server}

    def _save(self):
        if self.file:
            try:
                tmp = self.file.with_suffix(".tmp")
                tmp.write_text(json.dumps({"hits": self.hits, "rules": self.rules, "blocked": self.blocked}), "utf8")
                tmp.replace(self.file)
            except OSError:
                pass

    def log(self, text):
        if self.logfile:
            try:
                if self.logfile.exists() and self.logfile.stat().st_size > 100_000:
                    self.logfile.write_text(self.logfile.read_text("utf8")[-50_000:], "utf8")
                with self.logfile.open("a", encoding="utf8") as f:
                    f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {text}\n")
            except (OSError, ValueError):
                pass

    def _own(self, policy):
        now = time.time()
        return ", ".join(f"{sum(now - t < period for t in self.hits.get(policy, []))}/{limit} in {period}s"
                         for limit, period in self.rules.get(policy, ()))

    def _block(self, policy, seconds, server):
        """Nur verlängern, nie verkürzen."""
        until = time.time() + seconds
        if until > self.blocked.get(policy, [0])[0]:
            self.blocked[policy] = [until, server]

    def _wait(self, policy):
        """-> (Sekunden, vom Server gesperrt?)"""
        now = time.time()
        until, server = self.blocked.get(policy, (0, False))
        lock = self.locks()                     # eine Sperre des Servers gilt für Suchen und Abrufe gemeinsam
        if lock and lock[0] > until:
            until, server = lock
        wait = until - now
        own = self.hits.get(policy, [])
        every = sorted(t for v in self.hits.values() for t in v)
        for hits, limit, period in [(own, *r) for r in self.rules.get(policy, ())] + [(every, *SHARED)]:
            recent = [t for t in hits if now - t < period]
            if len(recent) >= limit:
                pause = recent[len(recent) - limit] + period - now + 0.3
                if pause > wait:
                    wait, server = pause, False
        return max(0, wait), server and wait > 0

    def wait_time(self, policy):
        return self._wait(policy)[0]

    def left(self):
        """-> (etwa noch mögliche Prüfungen, Sekunden bis danach wieder etwas frei wird).
        Eine Prüfung sind mindestens eine Suche und ein Abruf. Kurze Fenster zählen nicht, die wartet das Tool still ab."""
        now, hits = time.time(), {p: list(v) for p, v in list(self.hits.items())}
        every = [t for v in hits.values() for t in v]
        rows = [(hits.get(p, []), limit, period, 1) for p, r in list(self.rules.items()) for limit, period in r if period >= 300]
        best = None
        for times, limit, period, cost in rows + [(every, *SHARED, 2)]:
            recent = [t for t in times if now - t < period]
            row = (max(0, (limit - len(recent)) // cost), min(recent) + period - now if recent else 0)
            if best is None or row[0] < best[0] or row[0] == best[0] and row[1] > best[1]:
                best = row
        return best

    def locks(self):
        """Laufende Sperre des Servers -> (bis, True) oder None"""
        now = time.time()
        ends = [u for u, server in self.blocked.values() if server and u > now]
        return (max(ends), True) if ends else None

    def allow_probe(self):
        """Auf Wunsch des Nutzers trotz Sperre einmal anfragen, denn die Seite antwortet manchmal früher als angekündigt.
        -> 0 oder Sekunden bis zum nächsten erlaubten Versuch"""
        left = self.last_probe + 60 - time.time()
        if left > 0:
            return left
        self.last_probe = time.time()
        self.probe = {"search", *(p for p, (_, server) in self.blocked.items() if server)}
        return 0

    def acquire(self, policy):
        w, server = self._wait(policy)
        if policy in self.probe:
            w = 0
        if w > MAX_WAIT:
            if not server:
                self.log(f"{policy}: vorsorgliche Pause {w:.0f}s, eigene {self._own(policy)}")
            raise RateLimited(w, server)
        if w:
            time.sleep(w)
        self.hits.setdefault(policy, []).append(time.time())
        self._save()

    def update(self, policy, headers, status=200):
        rules, now = [], time.time()
        if policy in self.probe and status == 200:      # Seite antwortet: Sperre vorbei, ab jetzt zählt der Stand des Servers
            self.blocked.pop(policy, None)
            self.hits[policy] = [t for t in self.hits.get(policy, []) if now - t >= 300]
        self.probe.discard(policy)
        hits = self.hits.setdefault(policy, [])
        seen, penalized = [], False
        for name in filter(None, (headers.get("X-Rate-Limit-Rules") or "").split(",")):
            limits = headers.get(f"X-Rate-Limit-{name.strip()}") or ""
            states = headers.get(f"X-Rate-Limit-{name.strip()}-State") or ""
            seen.append(f"{name.strip()} Regeln {limits} Stand {states}")
            for lim, st in zip(limits.split(","), states.split(",")):
                try:
                    limit, period, _ = map(int, lim.split(":"))
                    used, _, penalty = map(int, st.split(":"))
                except ValueError:
                    continue
                rules.append((limit - 1 if limit > 5 else limit, period))     # Überziehen kostet bis zu 30 min Sperre
                # Andere Tools teilen sich dieselbe IP: fehlende Treffer als "gerade eben" nachtragen.
                own = sum(now - t < period for t in hits)
                if used > own and period <= 300:
                    hits.extend([now] * (used - own))
                elif used >= limit and used > own:       # langes Fenster, von anderen Tools gefüllt
                    self._block(policy, 300, False)
                if penalty:
                    penalized = True
                    self._block(policy, penalty, True)
        if rules:
            self.rules[policy] = rules
        hits.sort()
        self.hits[policy] = [t for t in hits if now - t < self.KEEP]
        if status == 429 or penalized:
            self.locked.add(policy)
            self.log(f"{policy}: SPERRE HTTP {status}, Retry-After {headers.get('Retry-After')}, {'; '.join(seen) or 'keine Regeln'}"
                     f", eigene {self._own(policy)}")
        elif policy in self.locked:
            self.locked.discard(policy)
            self.log(f"{policy}: wieder frei, HTTP {status}, {'; '.join(seen)}")
        self._save()

    def penalize(self, policy, seconds):
        self._block(policy, seconds, True)
        self._save()


def fmt_wait(s):
    return f"{int(s) + 1} s" if s < 90 else f"{round(s / 60)} min"


def _connect(address, timeout=None, source_address=None, **_):
    """Erst IPv4, dann IPv6, je Adresse nur kurz: Bei halb eingerichtetem IPv6 hängt sonst jede Verbindung."""
    host, port = address
    found = sorted(socket.getaddrinfo(host, port, type=socket.SOCK_STREAM), key=lambda a: a[0] != socket.AF_INET)
    error = None
    for family, kind, proto, _, addr in found[:4]:
        s = socket.socket(family, kind, proto)
        try:
            s.settimeout(CONNECT)
            s.connect(addr)
            s.settimeout(timeout)
            return s
        except OSError as e:
            error = e
            s.close()
    raise error or OSError(host)


class _Https(http.client.HTTPSConnection):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._create_connection = _connect


class _Handler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_Https, req)


_opener = urllib.request.build_opener(_Handler)


def _open(url, body=None):
    h = {"User-Agent": UA, "Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    with _opener.open(urllib.request.Request(url, data, h), timeout=ANSWER) as r:
        return json.load(r), r.headers


PRICE_FILTER = {"exalted", "chaos", "divine", "annul", "regal", "vaal", "alch", "aug", "transmute", "mirror"}     # einzeln filterbar


class NewestFirst:
    """Sperre, bei der das zuletzt geprüfte Item zuerst drankommt, denn das steht im Fenster."""

    def __init__(self):
        self.cond, self.busy, self.queue = threading.Condition(), False, []

    def __enter__(self):
        me = object()
        with self.cond:
            self.queue.append(me)
            self.cond.wait_for(lambda: not self.busy and self.queue[-1] is me)
            self.queue.remove(me)
            self.busy = True

    def __exit__(self, *a):
        with self.cond:
            self.busy = False
            self.cond.notify_all()


def cached(name, url, max_age):
    """Referenzdaten laden; bei Netzproblemen notfalls eine alte Kopie verwenden."""
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"{name}.json"
    if f.exists() and time.time() - f.stat().st_mtime < max_age:
        try:
            return json.loads(f.read_text("utf8"))
        except ValueError:
            pass
    try:
        data, _ = _open(url)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(data), "utf8")
        tmp.replace(f)
        return data
    except Exception as e:
        for old in (f, SEED / f.name):           # letzte Kopie, sonst die mitgelieferten Stammdaten
            if old.exists():
                return json.loads(old.read_text("utf8"))
        raise TradeError(tr("Daten ({name}) konnten nicht geladen werden: {e}", name=name, e=e)) from e


def reference(name):
    return cached(name, f"{BASE}/api/trade2/data/{name}", 86400)


def leagues():
    return [l["id"] for l in cached("leagues", f"{BASE}/api/trade2/data/leagues", 21600)["result"]]


class Client:
    def __init__(self, league, limiter=None):
        self.league = league
        self.limiter = limiter or RateLimiter()
        self.asked, self.oldest = 0, None       # je Prüfung: echte Anfragen, ältestes gespeichertes Ergebnis
        self.lock = NewestFirst()
        self.memo = {}

    # ---------- HTTP ----------
    def _request(self, policy, path, body=None):
        self.limiter.acquire(policy)
        self.asked += 1
        start = time.monotonic()
        try:
            data, h = _open(BASE + path, body)
            if (took := time.monotonic() - start) > SLOW:
                self.limiter.log(f"{policy}: langsame Antwort, {took:.1f}s")
            self.limiter.update(policy, h)
            return data
        except urllib.error.HTTPError as e:
            self.limiter.update(policy, e.headers, e.code)
            if e.code == 429:
                try:
                    w = int(e.headers.get("Retry-After"))
                except (TypeError, ValueError):
                    w = 60
                self.limiter.penalize(policy, w)
                raise RateLimited(self.limiter.wait_time(policy)) from e
            try:
                msg = json.load(e)["error"]["message"]
            except Exception:
                msg = e.reason
            if "too complex" in msg:
                raise TooComplex(tr("Zu viele Modifier für eine Suche ohne Anmeldung. Bitte einige abwählen.")) from e
            raise TradeError(tr("Trade-Seite meldet Fehler {code}: {msg}", code=e.code, msg=msg)) from e
        except (OSError, ValueError) as e:
            self.limiter.probe.clear()
            self.limiter.log(f"{policy}: keine Antwort nach {time.monotonic() - start:.1f}s, {type(e).__name__}: {e}")
            raise TradeError(tr("Trade-Seite nicht erreichbar: {e}", e=e)) from e

    def _search(self, query):
        key = json.dumps([self.league, query], sort_keys=True)
        hit = self.memo.get(key)
        if hit and time.time() - hit[0] < MEMO:
            self.oldest = min(self.oldest or hit[0], hit[0])
            return hit[1]
        r = self._request("search", f"/api/trade2/search/poe2/{urllib.parse.quote(self.league)}",
                          {"query": query, "sort": {"price": "asc"}})
        self.memo[key] = (time.time(), r)
        return r

    @staticmethod
    def _sample(ids, span=20):
        """Zehn der günstigsten Angebote, damit ein Abruf reicht: die ersten lückenlos, Mitte und Ende bleiben erhalten."""
        ids = ids[:span]
        n = len(ids)
        if n <= 10:
            return ids
        mid = n // 2
        low = [0, 1, 2] + [2 + round((mid - 2) * k / 3) for k in (1, 2)]
        return [ids[i] for i in low + [mid + round((n - 1 - mid) * k / 4) for k in range(5)]]

    def _fetch(self, search, count=None):
        key = f"fetch:{search['id']}:{count or ''}"
        hit = self.memo.get(key)
        if hit and time.time() - hit[0] < MEMO:
            return hit[1]
        out, ids = [], search["result"][:count] if count else self._sample(search["result"])
        for i in range(0, len(ids), 10):
            q = urllib.parse.urlencode({"query": search["id"], "realm": "poe2"})
            r = self._request("fetch", f"/api/trade2/fetch/{','.join(ids[i:i + 10])}?{q}")
            out += [x for x in r["result"] if x]
        res = []
        for x in out:
            p = x["listing"].get("price")
            if p and p.get("amount"):
                it = x["item"]
                res.append({"amount": p["amount"], "currency": p["currency"], "indexed": x["listing"].get("indexed", ""),
                            "name": " ".join(filter(None, (it.get("name"), it.get("typeLine")))),
                            "stack": it.get("stackSize") or 1, "ilvl": it.get("ilvl"), "corrupted": bool(it.get("corrupted")), "item": it,
                            "account": (x["listing"].get("account") or {}).get("name", "")})
        self.memo[key] = (time.time(), res)
        return res

    # ---------- Suche ----------
    def build_query(self, item, mods, need, discount, opts, top=None):
        """mods: aktive Modifier, need: wie viele davon mindestens passen müssen."""
        f_type, f_misc, equip = {}, {}, {}
        q = {"status": {"option": opts.get("status", "securable")}, "stats": []}
        if item.rarity == "Unique":
            q["type"] = item.base
            if item.name:
                q["name"] = item.name
            f_type["rarity"] = {"option": "unique"}
        elif item.gem_level or not item.category:
            q["type"] = item.base
            if item.gem_level:
                f_misc["gem_level"] = {"min": item.gem_level}
                if item.gem_sockets > 2:
                    f_misc["gem_sockets"] = {"min": item.gem_sockets}
        else:
            from .item import SEARCH_BY_BASE
            by_base = bool(item.base) if item.built else opts.get("base_only") or item.rarity == "Normal" or item.category.startswith(SEARCH_BY_BASE)
            if by_base:
                q["type"] = item.base
            else:
                f_type["category"] = {"option": item.category}
            f_type["rarity"] = {"option": "normal" if item.rarity == "Normal" else "nonunique"}
            if item.rarity == "Normal" and item.ilvl >= 75:
                f_type["ilvl"] = {"min": item.ilvl}
        if not item.corrupted:
            f_misc["corrupted"] = {"option": "false"}
        if item.unidentified:
            f_misc["identified"] = {"option": "false"}

        stats, must = [], []
        for m in mods:
            b = m.manual if getattr(m, "manual", None) is not None else m.bound(discount)
            rng = {} if b is None else ({"max": b} if m.lower_better else {"min": b})
            if m.kind == "prop":
                equip[m.prop] = {**rng, "max": top[1]} if top and m.prop == top[0] else rng
            else:
                (must if m.key else stats).append([{"id": i, "value": rng} if rng else {"id": i} for i in m.ids])
        # Pflichtwerte mit nur einer Kennung in eine Gruppe, die ganz zutreffen muss: Jede eigene Gruppe vergrößert die Suche
        single = [s[0] for s in must if len(s) == 1]
        if single:
            q["stats"].append({"type": "count", "value": {"min": len(single)}, "filters": single})
        q["stats"] += [{"type": "count", "value": {"min": 1}, "filters": s} for s in must if len(s) > 1]
        need -= len(must)
        if must and (need < 1 or not stats):
            pass                                 # nur die Pflichtwerte zählen
        elif stats:
            q["stats"].append({"type": "count", "value": {"min": need}, "filters": [x for s in stats for x in s]})
        else:
            q["stats"].append({"type": "and", "filters": []})
        filters = {"trade_filters": {"filters": {"collapse": {"option": "true"}}}}
        for name, f in (("type_filters", f_type), ("misc_filters", f_misc), ("equipment_filters", equip)):
            if f:
                filters[name] = {"filters": f}
        q["filters"] = filters
        return q

    def plan(self, item, base_only=False):
        """-> (Suchstufen von streng nach locker, Startstufe). Stufe: (Modifier, Mindesttreffer, Beschreibung)"""
        chosen = [m for m in item.mods if m.enabled]
        act = self._slim(item, chosen, base_only)           # zu umfangreich ohne Anmeldung: nur die wichtigsten bzw. besten Werte
        cut = len(act) < len(chosen)
        every = tr("die {k} besten von {n} Werten", k=len(act), n=len(chosen)) if cut else tr("alle gewählten Modifier")
        if item.rarity == "Unique":
            k = len([m for m in act if m.kind != "prop"])
            steps = [(act, k, every)]
            if k > 1:
                steps.append((act, (k + 1) // 2, tr("mindestens {a} der {k} besten Werte" if cut else "mindestens {a} von {k} gewählten Werten", a=(k + 1) // 2, k=k)))
            if act:
                steps.append(([], 0, tr("nur nach dem Namen, Werte egal")))
            return steps, 1 if cut else 0
        n = len([m for m in act if m.kind != "prop"])
        steps = [(act, n, every)]
        major = [m for m in act if not m.minor]
        nm = len([m for m in major if m.kind != "prop"])
        nk = len([m for m in major if m.key])
        if n - nm and nm:
            steps.append((major, nm, tr("ohne Nebenwerte (Regeneration, Lichtradius usw.)")))
        start = 0
        for miss in (1, 2, 3):
            if nm - miss >= max(1, nm / 2, nk + 1 if nk else 0):
                steps.append((major, nm - miss, tr("mindestens {a} von {b} wichtigen Modifiern", a=nm - miss, b=nm)
                              + (tr(", Pflichtwerte immer dabei") if nk else "")))
                if nm >= 5 and miss == 1:
                    start = len(steps) - 1       # 5 oder 6 passende Modifier gibt es fast nie: eine Suche sparen
        if nk and nm > nk:
            steps.append((major, nk, tr("nur nach den Pflichtwerten")))
        return steps, start

    @staticmethod
    def _cost(q):
        """Umfang einer Suche, wie ihn die Trade-Seite berechnet (gemessen, ohne Anmeldung sind rund 100 erlaubt)."""
        f = q["filters"]
        return (50 + 5 * sum(len(s["filters"]) + 1 for s in q["stats"]) + 10 * ("misc_filters" in f)
                + 10 * len(f.get("equipment_filters", {}).get("filters", {})))

    @classmethod
    def fits(cls, item, mods, base_only=False):
        """Nimmt die Trade-Seite eine Suche mit all diesen Modifiern ohne Anmeldung an?"""
        q = cls.build_query(None, item, mods, len(mods), 0, {"base_only": base_only})
        f = q["filters"]
        spare = 10 if "category" in f.get("type_filters", {}).get("filters", {}) and "misc_filters" in f else 0       # darauf verzichtet _search_fitting
        return cls._cost(q) <= 95 + spare

    @classmethod
    def _slim(cls, item, mods, base_only=False):
        """Lässt Modifier weg, bis die Suche ohne Anmeldung erlaubt ist. Uniques behalten die besten Würfe."""
        mods = list(mods)
        if item.rarity == "Unique":
            def worth(m):
                return m.kind != "prop", 0.5 if m.roll is None else m.roll, not m.minor
        else:
            main = max((m for m in mods if m.kind == "prop"), key=lambda m: m.value or 0, default=None)

            def worth(m):                        # Hauptwert bleibt, weitere Abwehrwerte kosten am meisten Umfang
                return m.key, m is main, m.kind != "prop", not m.minor, -(m.tier or 5), 0.5 if m.roll is None else m.roll
        while len(mods) > 1 and not cls.fits(item, mods, base_only):
            mods.remove(min(reversed(mods), key=worth))
        return mods

    def _search_fitting(self, query):
        """Zu umfangreiche Suchen schrittweise um Nebenfilter kürzen, die Modifier bleiben erhalten."""
        q = json.loads(json.dumps(query))
        f = q["filters"]
        types = f.get("type_filters", {}).get("filters", {})
        cuts = [lambda: f.pop("trade_filters", None)]                       # Zusammenfassen nach Verkäufer
        if "category" in types:
            cuts.append(lambda: types.pop("rarity", None))
            cuts.append(lambda: f.pop("misc_filters", None))                # korrumpiert ja/nein
        if self._cost(q) > 95 and "category" in types:
            cuts.pop()()                                                    # spart sicher genug, ohne abgelehnten Versuch
        elif self._cost(q) > 95:
            cuts.pop(0)()
        while True:
            try:
                return self._search(q)
            except TooComplex:
                if not cuts:
                    raise
                cuts.pop(0)()

    def _near(self, item, main, steps, level, first, discount, opts, prices, progress):
        """Sind die Vergleichsitems viel stärker, Items mit ähnlichem Hauptwert suchen und dafür bei den Modifiern großzügiger sein.
        -> (Suche, Angebote, Stufe) oder None, wenn es keine gibt oder selbst die stärkeren billiger sind."""
        keys = [m for m in steps[level][0] if m.key]
        last = ([m for m in steps[level][0] if m.kind == "prop"] + keys, len(keys),
                tr("ähnliche DPS, Pflichtwerte dabei") if keys else tr("ähnliche DPS, übrige Modifier egal"))
        weapon = main.prop in DPS
        tries = [(mods, need, tr("ähnliche DPS, {desc}" if weapon else "ähnlicher Abwehrwert, {desc}", desc=desc))
                 for mods, need, desc in steps[level + 1:][:1] or ([] if weapon else steps[level:][:1])]
        if weapon:                               # bei Rüstungen machen die Modifier den Preis, ohne sie wäre er zu niedrig
            tries.append(last)
        found = None
        for step in tries:
            if self.limiter.wait_time("search") > 2:        # Zusatzsuche: dafür nicht warten lassen
                break
            progress(tr("Suche: {desc} …", desc=step[2]))
            r = self._search_fitting(self.build_query(item, step[0], step[1], discount, opts, (main.prop, round(main.value * NEAR, 1))))
            if r["result"]:
                found = r, step
            if r["total"] >= ENOUGH:
                break
        if not found or self.limiter.wait_time("fetch") > 2:
            return None
        r, step = found
        near = self._fetch(r)
        if not near:
            return None
        if prices:
            strong, own = (prices.to_ex(x[0]["amount"], x[0]["currency"]) for x in (first, near))
            if strong is not None and own is not None and strong < own:
                return None                      # für weniger Geld gibt es schon eine stärkere: die ist der Maßstab
        return r, near, step

    def check(self, item, discount, opts, progress=lambda s: None, prices=None):
        with self.lock:
            steps, i = self.plan(item, opts.get("base_only", False))
            active = [m for m in item.mods if m.enabled]
            if opts.get("exact"):
                i = 0
            best, tried = None, set()
            self.asked, self.oldest = 0, None
            # Zuerst mit allen Werten suchen. Gelockert wird nur, wenn es so nichts gibt oder alles davon schon lange unverkauft ist.
            strict = not item.built and item.rarity != "Unique" and len(steps) > 1 and steps[0][1] > 0
            start, full_match, old = i, None, False
            if strict:
                i = 0
            while i not in tried and len(tried) < (3 if not best or not best[0]["total"] or old else 2):
                mods, need, desc = steps[i]
                tried.add(i)
                wait = self.limiter.wait_time("search")
                progress(tr("Warte {t} auf die Trade-Seite …", t=fmt_wait(wait)) if 2 < wait <= MAX_WAIT
                         else tr("Suche: {desc} …", desc=desc))
                try:
                    try:
                        r = self._search_fitting(self.build_query(item, mods, need, discount, opts))
                    except TooComplex:           # Grenze strenger als gemessen: noch zwei Werte weglassen
                        few = [m for m in mods if m.key or m.kind == "prop"]
                        few += [m for m in mods if m not in few][:-2]
                        few = [m for m in mods if m in few]
                        if len(few) == len(mods) or not few:
                            raise
                        k = len([m for m in few if m.kind != "prop"])
                        mods, need = few, min(need, max(1, k - 1, len([m for m in few if m.key])))
                        desc = tr("mindestens {a} der {k} besten Werte", a=need, k=k)
                        steps[i] = mods, need, desc
                        r = self._search_fitting(self.build_query(item, mods, need, discount, opts))
                except TradeError:
                    if best and best[0]["total"]:
                        break
                    raise
                if best is None or r["total"] >= ENOUGH or r["total"] > best[0]["total"]:
                    best = (r, desc, i)
                elif i < best[2]:
                    break                        # strenger ergab zu wenig, das lockere Ergebnis bleibt
                if item.built and r["total"]:
                    break                        # Item-Suche: gibt es Treffer mit allem Gewählten, zählen nur die
                if strict and i == 0:
                    full_match = r["total"], self._fetch(r) if r["result"] else []
                    if any(not is_stale(l) for l in full_match[1]):
                        break
                    old = bool(full_match[1])
                    i = start or (1 if old else min(2, len(steps) - 1))
                    continue
                if r["total"] > MANY and i > 0 and len(tried) == 1:
                    i = 0                        # sehr viele Treffer: gibt es auch genug mit allen Modifiern?
                elif r["total"] < ENOUGH and i + 1 < len(steps):
                    i = min(i + (1 if r["total"] or item.rarity == "Unique" else 2), len(steps) - 1)       # gar nichts: gleich zwei Stufen lockern
                    if best[0]["total"] and not steps[i][0]:
                        break                    # wenige passende sagen mehr als alle mit gleichem Namen
                else:
                    break
            r, desc, level = best
            used, need = steps[level][0], steps[level][1]
            if (keys := [m for m in used if m.key]) and need <= len(keys):
                used = [m for m in used if m.key or m.kind == "prop"]          # die übrigen Werte waren egal
            progress(tr("Lade Angebote …"))
            listings = self._fetch(r, 10 if item.built else None) if r["result"] else []      # Item-Suche: die zehn billigsten
            full = len([m for m in steps[level][0] or active if m.kind != "prop"])
            main = None if item.rarity == "Unique" else max((m for m in used if m.prop in DPS + DEFENCE and m.value), key=lambda m: m.value, default=None)
            above, relaxed = False, level > 0
            if main and listings and not item.built and getattr(main, "manual", None) in (None, main.bound(discount)):      # eigene Vorgabe gilt
                dps = sorted(compare.properties(l["item"]).get(main.prop, 0) for l in listings)
                above = dps[len(dps) // 2] > main.value * NEAR
            if above and (not strict or level or old or main.prop in DPS):      # Rüstungen: frische Angebote mit allen Werten bleiben der Maßstab, mit Hinweis
                try:
                    near = self._near(item, main, steps, level, listings, discount, opts, prices, progress)
                except TradeError:
                    near = None                  # das erste Ergebnis bleibt, mit Hinweis
                if near:
                    r, listings, (used, need, desc) = near
                    above, relaxed = False, True
            return {"total": r["total"], "span": min(10 if item.built else 20, len(r["result"])), "listings": listings, "desc": desc, "relaxed": relaxed, "used": used,
                    "above": above, "main": main and main.prop, "missed": full - need, "searches": len(tried),
                    "saved": self.oldest if not self.asked else None,       # ohne neue Anfrage beantwortet
                    "wanted": compare.snapshot(steps[0 if full_match and full_match[1] else level][0] or active, discount),
                    "exact": full_match[1] if full_match and relaxed else [],       # passen ganz, sind aber alle schon lange unverkauft oder viel stärker
                    "no_exact": bool(full_match) and not full_match[1],
                    "url": f"{BASE}/trade2/search/poe2/{urllib.parse.quote(self.league)}/{urllib.parse.quote(r['id'])}"}


    def cheapest(self, item, mods, status="securable"):
        """Die zehn billigsten Angebote mit genau diesen Werten -> (Treffer, Angebote). Kostet eine Prüfung."""
        with self.lock:
            r = self._search_fitting(self.build_query(item, mods, len([m for m in mods if m.kind != "prop"]), 0, {"status": status}))
            return r["total"], self._fetch(r, 10) if r["result"] else []

    def search_url(self, item, status="securable"):
        """Link zur fertigen Suche auf der Trade-Seite. Kostet keine Anfrage."""
        mods = [m for m in item.mods if m.enabled]
        q = self.build_query(item, mods, len([m for m in mods if m.kind != "prop"]), 0, {"status": status})
        return self._link(q)

    def _link(self, q):
        text = json.dumps({"query": q, "sort": {"price": "asc"}}, ensure_ascii=False, separators=(",", ":"))
        return f"{BASE}/trade2/search/poe2/{urllib.parse.quote(self.league)}?q={urllib.parse.quote(text, safe='')}"

    def offer_url(self, offer, status="securable"):
        """Link, der auf der Trade-Seite nur dieses Angebot zeigt, None ohne Verkäufer. Kostet keine Anfrage.
        Gekauft wird dort, denn dafür braucht es die Anmeldung, und die hat dieses Tool nicht."""
        it, account = offer.get("item") or {}, offer.get("account")
        if not account or not (it.get("baseType") or it.get("typeLine")):
            return None
        trade = {"account": {"input": account}}
        if offer["currency"] in PRICE_FILTER:
            trade["price"] = {"option": offer["currency"], "min": offer["amount"], "max": offer["amount"]}
        filters = {"trade_filters": {"filters": trade}}
        if offer.get("ilvl"):
            filters["type_filters"] = {"filters": {"ilvl": {"min": offer["ilvl"], "max": offer["ilvl"]}}}
        q = {"status": {"option": status}, "type": it.get("baseType") or it["typeLine"], "stats": [{"type": "and", "filters": []}], "filters": filters}
        if it.get("rarity") == "Unique" and it.get("name"):
            q["name"] = it["name"]
        return self._link(q)

    def market_price(self, name, prices):
        """Mittlerer Angebotspreis in Exalted für ein Item ohne Kurs, None ohne Angebote."""
        if (known := prices.offer(name)) is not None:
            return known[1]
        with self.lock:
            r = self._search({"status": {"option": "securable"}, "type": name, "stats": [{"type": "and", "filters": []}]})
            found = self._fetch(r, 10) if r["result"] else []
        # Bei Stapeln ist unklar, ob der Preis pro Stück gilt.
        ex = [e for l in found if l["stack"] == 1 and (e := prices.to_ex(l["amount"], l["currency"])) is not None]
        value = ex[len(ex) // 2] if ex else None
        prices.keep(name, value)
        return value


class Prices:
    """Kurse von poe.ninja, alles umgerechnet in Exalted Orbs."""
    TYPES = ("Currency", "Fragments", "Runes", "Expedition", "SoulCores", "Delirium", "Breach", "Ritual", "Abyss",
             "Essences", "UncutGems", "LineageSupportGems", "Idols", "Verisium", "Forgemarks")

    REFRESH = 1800
    FRESH = 600              # so lange gibt poe.ninja seine Kurse selbst frei, öfter fragen bringt nichts Neues
    REMEMBER = 365 * 86400   # praktisch die ganze Liga (Datei je Liga): so lange bleibt ein alter Marktpreis bekannt, um billige nicht ständig neu zu suchen
    OFFER = 6 * 3600         # so lange gilt ein Marktpreis, jede neue Suche geht vom Anfragelimit ab

    def __init__(self, league, static):
        self.league = league
        self.ids = {e["text"]: e["id"] for g in static["result"] for e in g["entries"] if e["id"] != "sep"}
        self.data = {"exalted": 1.0}
        self.units = {}              # gehandelte Stückzahl laut poe.ninja
        self.thin = set()            # kaum gehandelt, der Kurs ist Zufall
        self.traded = {}             # id -> (Währung mit dem meisten Umsatz, Stückzahl je Währung)
        self.market = {}             # Marktpreise für Items ohne Kurs: Name -> [Zeit, Preis]
        self.file = CACHE / ("market_" + "".join(c if c.isalnum() else "_" for c in league) + ".json")
        try:
            self.market = {n: [float(at), v] for n, (at, v) in json.loads(self.file.read_text("utf8")).items()}
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        self.loaded = self.stamp = 0.0      # letzter Versuch, tatsächliches Alter der ältesten Kurse
        self.lock = threading.Lock()

    def outdated(self):
        """Gibt es bei poe.ninja wohl neuere Kurse?"""
        return time.time() - self.stamp >= self.FRESH

    def offer(self, name):
        """Gemerkter Marktpreis -> [Zeit, Preis oder None] oder None, wenn noch nicht oder vor zu langer Zeit gesucht."""
        hit = self.market.get(name)
        return hit if hit and 0 <= time.time() - hit[0] < self.OFFER else None

    def last(self, name):
        """Letzter bekannter Marktpreis, auch wenn er inzwischen älter ist -> [Zeit, Preis oder None] oder None"""
        hit = self.market.get(name)
        return hit if hit and 0 <= time.time() - hit[0] < self.REMEMBER else None

    def keep(self, name, value):
        self.market[name] = [time.time(), value]
        try:
            CACHE.mkdir(exist_ok=True)
            self.file.write_text(json.dumps({n: h for n, h in self.market.items() if self.last(n)}), "utf8")
        except OSError:
            pass

    def refresh(self, now=False):
        """Alle Kurse laden, falls älter als 30 Minuten (now: 10). Bei Ausfall bleiben die alten Kurse gültig."""
        with self.lock:
            if not self.outdated() if now else time.time() - self.loaded < self.REFRESH:
                return
            limit = (self.FRESH if now else self.REFRESH) - 60
            data, ids, ok, thin, units, traded = {"exalted": 1.0}, {}, 0, set(), {}, {}
            slug = "".join(c if c.isalnum() else "_" for c in self.league)

            def get(typ):
                q = urllib.parse.urlencode({"league": self.league, "type": typ})
                try:
                    return cached(f"ninja_{slug}_{typ}", f"{NINJA}?{q}", limit)
                except TradeError:
                    return None
            with ThreadPoolExecutor(5) as pool:
                loaded = list(pool.map(get, self.TYPES))
            for d in loaded:
                try:
                    core = d["core"]
                    ex = 1.0 if core["primary"] == "exalted" else core["rates"]["exalted"]
                    for l in d["lines"]:
                        if l.get("primaryValue"):
                            data[l["id"]] = l["primaryValue"] * ex
                            volume = l.get("volumePrimaryValue") or 0
                            units[l["id"]] = volume / l["primaryValue"]
                            if volume / l["primaryValue"] < 10 and volume * ex < 1000:
                                thin.add(l["id"])
                            if l.get("maxVolumeCurrency") and l.get("maxVolumeRate"):
                                traded[l["id"]] = l["maxVolumeCurrency"], float(l["maxVolumeRate"])
                    data[core["primary"]] = ex
                    ids.update({i["name"]: i["id"] for i in d.get("items", []) if i.get("name")})
                    ok += 1
                except (TradeError, KeyError, TypeError):
                    continue
            self.data = {**self.data, **data, "exalted": 1.0}
            self.ids = {**ids, **self.ids}
            self.thin, self.units, self.traded = thin, units, {**self.traded, **traded}
            files = [CACHE / f"ninja_{slug}_{typ}.json" for typ, d in zip(self.TYPES, loaded) if d]
            self.stamp = min((f.stat().st_mtime for f in files if f.exists()), default=0.0)
            # Teilausfall: in 2 Minuten erneut versuchen statt erst nach einer halben Stunde.
            self.loaded = time.time() if ok == len(self.TYPES) else time.time() - self.REFRESH + 120

    def ready(self, wait):
        """Fällige Kurse im Hintergrund laden. Gewartet wird nur, solange es noch gar keine gibt, höchstens wait Sekunden."""
        if time.time() - self.loaded >= self.REFRESH:
            job = threading.Thread(target=self.refresh, daemon=True)
            job.start()
            if len(self.data) < 2:
                job.join(wait)
        return len(self.data) > 1

    def lookup(self, name):
        """-> (id, Preis in Exalted oder None)"""
        cid = self.ids.get(name)
        return cid, self.data.get(cid)

    def ratio(self, name):
        """Was ein Stück im Currency Exchange einbringt -> ("0,222 ex", "81,5 : 1 chaos", "chaos") oder None.
        Der Erlös steht immer in Exalted, daneben der Preis in der Währung mit dem meisten Umsatz."""
        hit = self.traded.get(self.ids.get(name))
        if not hit:
            return None
        cur, per = hit
        pair = f"{_fmt(per)} : 1 {SHORT.get(cur, cur)}" if per > 1.005 else fmt_price(1 / per, cur)
        ex = self.to_ex(1 / per, cur)
        if ex is None or self.ids.get(name) == "exalted":       # ein Exalted ist immer 1 ex, da sagt nur das Verhältnis etwas
            return pair, "", cur
        return fmt_price(ex, "exalted"), "" if cur == "exalted" and per <= 1.005 else pair, cur

    def is_thin(self, name):
        return self.ids.get(name) in self.thin

    def confidence(self, name):
        """Wie verlässlich ist der Kurs? 3 hoch, 2 mittel, 1 niedrig."""
        cid = self.ids.get(name)
        if cid == "exalted":
            return 3                 # Recheneinheit
        if cid not in self.data:
            return 1                 # Marktangebote statt Kurs
        if cid in self.thin:
            return 1
        return 3 if self.units.get(cid, 0) >= 100 else 2

    def similar(self, name):
        """Verlässlicher Kurs des nächsten Levels: ("Level 18", Preis) oder None."""
        m = re.search(r"\((Level|Tier) (\d+)\)$", name)
        if not m:
            return None
        best = None
        for n, cid in self.ids.items():
            k = re.search(r"\((?:Level|Tier) (\d+)\)$", n)
            if k and n[:k.start()] == name[:m.start()] and n != name and cid in self.data and cid not in self.thin:
                dist = abs(int(k[1]) - int(m[2]))
                if best is None or dist < best[0]:
                    best = (dist, f"{m[1]} {k[1]}", self.data[cid])
        return best and best[1:]

    def to_ex(self, amount, currency):
        r = self.data.get(currency)
        return amount * r if r else None


def stack_size(raw):
    m = re.search(r"^(?:Stack Size|Stapelgröße): ([\d.,]+)", raw, re.M)
    return int(re.sub(r"\D", "", m[1])) if m else 1


SHORT = {"exalted": "ex", "divine": "div", "chaos": "chaos", "annul": "annul", "mirror": "mirror"}


def _fmt(v):
    return decimal(f"{v:.0f}" if v >= 100 else f"{v:.3g}")


def fmt_price(amount, currency):
    return f"{_fmt(amount)} {SHORT.get(currency, currency)}"


def fmt_ex(v, prices):
    """Exalted-Wert lesbar machen: ab einem Divine in Divine."""
    div = prices.data.get("divine")
    return f"{_fmt(v / div)} div" if div and v >= div else f"{_fmt(v)} ex"


STALE = 3 * 86400        # so lange unverkauft: der Preis ist vermutlich zu hoch


def age_seconds(listing):
    try:
        t = datetime.fromisoformat(listing["indexed"].replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - t).total_seconds()
    except (ValueError, TypeError, KeyError):
        return 0


def is_stale(listing):
    return age_seconds(listing) >= STALE


def summarize(listings, prices):
    """Mindestpreis, Spanne und Mitte. Die Liste kommt bereits nach Preis sortiert vom Server.

    Die Mitte zählt nur Angebote der letzten Tage, sofern es mindestens drei davon gibt: was lange
    unverkauft liegt, ist vermutlich zu teuer.
    """
    if not listings:
        return None

    def ex(l):
        return prices.to_ex(l["amount"], l["currency"])
    fresh = [l for l in listings if not is_stale(l)]
    pool = fresh if len(fresh) >= 3 else listings
    mid = pool[len(pool) // 2]
    known = sorted(e for e in map(ex, listings) if e is not None)
    return {"min": listings[0], "max": listings[-1], "mid": mid, "count": len(listings),
            "min_ex": ex(listings[0]), "max_ex": ex(listings[-1]), "mid_ex": ex(mid),
            "stale": len(listings) - len(fresh), "fresh_only": pool is fresh and len(fresh) < len(listings),
            "min_stale": is_stale(listings[0]),
            # einzelnes Lockangebot weit unter den nächsten Preisen
            "warn": len(known) >= 5 and known[0] < known[2] * 0.5}


def verdict(summary, relaxed, limit):
    """-> "scrap", "maybe_scrap", "keep" oder None (kein Kurs). Maßstab ist die Mitte, nicht das evtl. gelockte Minimum."""
    value = summary and summary["mid_ex"]
    if value is None:
        return None
    if value >= limit:
        return "keep"
    # Gelockerte Suche: die Vergleichsitems sind schwächer, das eigene könnte mehr wert sein.
    return "maybe_scrap" if relaxed else "scrap"


def confidence(result, summary, prices):
    """Sicherheit der Preisschätzung für ein Item: (3 hoch / 2 mittel / 1 niedrig, Gründe)."""
    points, why = 3, []
    total = result["total"]
    if total < 5:
        points, why = 1, [tr("nur {n} Treffer", n=total)]
    elif total < 20:
        points, why = 2, [tr("nur {n} Treffer", n=total)]
    if result.get("missed"):
        points -= 1 if result["missed"] == 1 else 2
        why.append(tr("1 Modifier fehlt") if result["missed"] == 1 else tr("{n} Modifier fehlen", n=result["missed"]))
    ex = sorted(e for l in result["listings"] if (e := prices.to_ex(l["amount"], l["currency"])) is not None)
    if len(ex) >= 4 and ex[len(ex) * 3 // 4] > 4 * ex[len(ex) // 4]:
        points -= 1
        why.append(tr("Preise streuen stark"))
    if result.get("above"):
        points -= 2
        why.append(tr("Vergleichsitems stärker"))
    if summary["stale"] * 2 > summary["count"]:
        points -= 1
        why.append(tr("meist alte Angebote"))
    return max(1, points), why
