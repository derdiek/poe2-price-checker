"""Vergleicht ein Angebot der Trade-Seite mit den gesuchten Werten. Nutzt nur Daten, die beim Abruf schon dabei sind."""
import re

from .item import DEFENCES, EXPLICIT_GROUPS, NUM, RESIST, _key

LINK = re.compile(r"\[(?:[^\]|]*\|)?([^\]]*)\]")            # [Physical|Physical] -> Physical
GROUPS = ("enchantMods", "implicitMods", "runeMods", "explicitMods", "utilityMods")


def plain(text):
    return LINK.sub(r"\1", text)


def _norm(stat_id):
    group, _, rest = stat_id.partition(".")
    return f"explicit.{rest}" if group in EXPLICIT_GROUPS else stat_id


def listing_mods(raw, stats):
    """-> [{id, text, value}] in der Reihenfolge des Items"""
    out = []
    for group in GROUPS:
        for m in raw.get(group) or []:
            text, stat = (m, "") if isinstance(m, str) else (m.get("description", ""), m.get("hash", ""))
            text, stat = plain(text), stat.removeprefix("stat.")
            hits, inverted = stats.match(text)
            nums = next((h[3] for h in hits if h[1].split(".", 1)[1] == stat.partition(".")[2]), None)
            stat = next((h[1] for h in hits if h[1].split("|")[0] == stat), stat)        # Auswahlwerte: ...|15 steht nur in der Liste
            value = sum(nums) / len(nums) if nums else None
            out.append({"id": _norm(stat), "text": text, "value": -value if inverted and value is not None else value})
    return out


def properties(raw):
    """Waffen- und Rüstungswerte, wie die Trade-Seite sie filtert (mit voller Qualität)."""
    ext = raw.get("extended") or {}
    out = {k: ext[k] for k in ("dps", "pdps", "edps", "ar", "ev", "es") if ext.get(k)}
    for p in raw.get("properties") or []:
        name, pid = plain(p["name"]), None
        if name.lower() == "block chance":
            pid = "block"
        elif name == "Spirit":
            pid = "spirit"
        else:
            pid = DEFENCES.get(name)
        if pid and pid not in out and p.get("values") and (n := re.search(NUM, p["values"][0][0].replace(",", ""))):
            out[pid] = float(n.group())
    return out


def prop_text(raw, name):
    return next((p["values"][0][0] for p in raw.get("properties") or [] if plain(p["name"]) == name and p.get("values")), "")


def elemental_resistance(mods):
    total = 0
    for m in mods:
        if (r := RESIST.match(_key(m["text"]))) and m["value"] is not None and "maximum" not in r[1]:
            total += m["value"] * (3 if r[1] == "all elemental" else sum(e in r[1] for e in ("fire", "cold", "lightning")))
    return total


def snapshot(mods, discount):
    """Gesuchte Werte festhalten, denn die Auswahl am Item kann sich danach ändern."""
    return [{"text": m.shown or m.text, "kind": m.kind, "prop": m.prop, "ids": list(m.ids), "own": m.value, "lower": m.lower_better,
             "bound": m.manual if getattr(m, "manual", None) is not None else m.bound(discount)} for m in mods]


def matches(wanted, raw, stats):
    """-> (wie viele der gesuchten Werte passen, wie viele gesucht wurden)"""
    rows = compare(wanted, raw, stats)[0]
    return sum(r["state"] == "ok" for r in rows), len(rows)


def _total(same):
    """Gleiche Modifier zusammenzählen wie die Trade-Seite. Getrennt stehen sie da, wenn einer davon z. B. gecraftet oder fixiert ist."""
    values = [m["value"] for m in same]
    if len(same) == 1 or None in values:
        return same[0]["text"], values[0]
    value = sum(values)
    text = same[0]["text"]
    if len(re.findall(NUM, text)) == 1:
        return re.sub(NUM, lambda n: ("+" if n[0][0] == "+" else "") + f"{abs(value) if n[0][0] != '-' else value:g}", text), value
    return " + ".join(m["text"] for m in same), value


def compare(wanted, raw, stats):
    """-> (Zeilen zu den gesuchten Werten, übrige Modifier des Angebots)
    Zeile: text, own, value, state = ok | low (vorhanden, aber zu schwach) | missing"""
    mods, props, rows, used = listing_mods(raw, stats), properties(raw), [], set()
    for s in wanted:
        text, value, there = s["text"], None, False
        if s["kind"] == "prop":
            value = props.get(s["prop"])
            there = value is not None
        elif s["kind"] == "pseudo":
            value = elemental_resistance(mods)
            there = value > 0
        else:
            ids = {_norm(i) for i in s["ids"]}
            hits = [i for i, m in enumerate(mods) if m["id"] in ids]
            if hits:
                there = True
                used.update(hits)
                found = {}
                for i in hits:
                    found.setdefault(mods[i]["id"], []).append(mods[i])
                text, value = (min if s["lower"] else max)((_total(same) for same in found.values()), key=lambda x: x[1] or 0)
        if not there:
            state, value = "missing", None
            if s["kind"] not in ("prop", "pseudo"):
                text = re.sub(NUM, "#", text)
        elif s["bound"] is None or value is None:
            state = "ok"
        else:
            state = "ok" if (value <= s["bound"] + .01 if s["lower"] else value >= s["bound"] - .01) else "low"
        rows.append({"text": text, "own": s["own"], "value": value, "state": state, "kind": s["kind"]})
    return rows, [m["text"] for i, m in enumerate(mods) if i not in used]
