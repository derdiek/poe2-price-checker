"""Deutsch/Englisch. Schlüssel ist der deutsche Text, {name} sind Platzhalter."""
import os
import sys

EN = {
    # Hauptfenster
    "Version {v}": "Version {v}", "aktuell": "up to date", "Version {v} ist da (du hast {own})": "Version {v} is out (you have {own})",
    "Nach Updates suchen": "Check for updates", "Jetzt aktualisieren": "Update now", "Downloadseite öffnen": "Open download page",
    "Automatisch nach Updates suchen": "Check for updates automatically",
    "suche …": "checking …", "lade {n} %": "loading {n}%", "starte neu …": "restarting …",
    "Die Suche nach Updates hat nicht geklappt. Versuch es später noch einmal.": "Checking for updates failed. Please try again later.",
    "Der Download hat nicht geklappt. Versuch es später noch einmal.": "The download failed. Please try again later.",
    "Die geladene Datei ist unvollständig oder verändert. Es wurde nichts installiert.": "The downloaded file is incomplete or changed. Nothing was installed.",
    "In den Ordner des Tools kann nicht geschrieben werden. Lade die neue Version bitte von Hand.": "The tool's folder is not writable. Please download the new version yourself.",
    "Die neue Version startet nicht. Du benutzt weiter die bisherige.": "The new version does not start. You keep using the current one.",
    "Liga": "League", "Taste": "Hotkey", "Sprache": "Language",
    "Verschrotten unter (ex)": "Scrap below (ex)",
    "Noch etwa 1 Prüfung frei, danach Pause ({t}).": "About 1 check left, then a break ({t}).",
    "Noch etwa {n} Prüfungen frei, danach Pause ({t}).": "About {n} checks left, then a break ({t}).",
    "Noch etwa {n} Prüfungen frei.": "About {n} checks left.",
    "Keine Prüfung mehr frei, weiter in {t}.": "No checks left, continues in {t}.",
    "{what} Dauert schon {n} s.": "{what} {n} s so far.",
    "Suche Marktpreise …": "Searching market prices …",
    "Fehlende Preise suchen ({n})": "Search missing prices ({n})",
    "Alte Preise neu laden ({n})": "Reload old prices ({n})", "Preis von vor {n} h": "price from {n} h ago", "Preis von vor {n} Tagen": "price from {n} days ago",
    "keine Angebote": "no listings", "wird gesucht …": "searching …", "wartet": "waiting", "noch nicht gesucht": "not searched yet",
    "Angehalten, damit noch Prüfungen für Items frei bleiben.": "Paused to keep some checks free for items.",
    "Kurze Pause wegen des Anfragelimits, geht gleich weiter.": "Short pause due to the request limit, continuing shortly.",
    "pro Stück, Menge unbekannt": "each, amount unknown",
    "Preisfenster schließen": "Close price window",
    "Nach Zeit": "After a time",
    "Beim Loslassen von {key}": "When releasing {key}",
    "Gar nicht": "Never",
    "Sekunden:": "Seconds:",
    "Bleibt offen bis Esc oder ✕.": "Stays open until Esc or ✕.",
    "{key} halten, bis der Preis da ist. Mit der Maus darauf bleibt es offen.":
        "Hold {key} until the price is shown. With the mouse over it, it stays open.",
    "Strg": "Ctrl",
    "Umschalt": "Shift",
    "Bitte mehr als 0 und höchstens 60 Sekunden eingeben.": "Please enter more than 0 and at most 60 seconds.",
    "Fenster schließt nach {v} s, außer die Maus ist darüber.": "Window closes after {v} s unless the mouse is over it.",
    "Nur exakt gleiche Basis vergleichen": "Compare exact same base only",
    "Preisliste öffnen": "Open price list",
    "Name oder Item": "Name or item",
    "Ab": "From",
    "Einfügen": "Paste",
    "Gib einen Namen ein oder wähle eine Itemart, dann stehen hier nur gültige Modifier.":
        "Type a name or choose an item type, then only valid modifiers show up here.",
    "Strg+V: kopiertes Item oder Bild aus einem Guide einfügen (Bildausschnitt mit Win+Umschalt+S)":
        "Ctrl+V: paste a copied item or a picture from a guide (capture it with Win+Shift+S)",
    "Strg+V: kopiertes Item oder Text aus einem Guide einfügen": "Ctrl+V: paste a copied item or text from a guide",
    "Lese das Bild …": "Reading the picture …",
    "Kein Bild in der Zwischenablage.": "There is no picture in the clipboard.",
    "Kopiere ein Item im Spiel, Text aus einem Guide oder einen Bildausschnitt (Win+Umschalt+S), dann hier einfügen.":
        "Copy an item in the game, text from a guide or a screenshot (Win+Shift+S), then paste it here.",
    "Kopiere ein Item im Spiel oder Text aus einem Guide, dann hier einfügen.": "Copy an item in the game or text from a guide, then paste it here.",
    "Im Text steht keine Itemart und kein bekanntes Item. Wähle erst die Itemart und füge dann noch einmal ein.":
        "The text names no item type and no known item. Choose the item type first, then paste again.",
    "Keinen passenden Modifier erkannt. Nimm den Bildausschnitt möglichst nah am Text auf.": "No matching modifier recognized. Crop the screenshot closely around the text.",
    "Unique aus dem Guide erkannt. Gesucht wird nach dem Namen, Werte kannst du erhöhen.": "Unique recognized from the guide. The search goes by its name, and you can raise values.",
    "Aus dem Guide übernommen, mit {n} % Abschlag auf die Werte.": "Taken from the guide, with values lowered by {n} %.",
    "Aus dem Guide übernommen. Wie hoch die Werte sein sollen, legst du bei „Stufe“ oder „Ab“ fest.": "Taken from the guide. Set how high the values should be under “Tier” or “From”.",
    "Auf diesem Item nicht möglich: {list}": "Not possible on this item: {list}",
    "Alle Modifier mit veränderlichem Wert sind schon dabei. Erhöhe bei „Ab“, was dir wichtig ist. Der Rest bleibt egal.":
        "All modifiers with a variable value are ticked. Raise “From” where it matters to you. The rest is ignored.",
    "Aus deinem Item übernommen, mit {n} % Abschlag auf die Werte.": "Taken from your item, with values lowered by {n}%.",
    "Nicht übernommen: {list}": "Left out: {list}",
    "Das Item ist nicht identifiziert, seine Modifier sind deshalb unbekannt.": "This item is unidentified, so its modifiers are unknown.",
    "Zwei beliebte Modifier sind schon dabei, weitere haben in der Liste ein ★. Mit ✕ nimmst du sie weg.":
        "Two popular modifiers are already added, more are marked ★ in the list. Remove them with ✕.",
    "Ein beliebter Modifier ist schon dabei, weitere haben in der Liste ein ★. Mit ✕ nimmst du ihn weg.":
        "One popular modifier is already added, more are marked ★ in the list. Remove it with ✕.",
    "Item-Suche": "Item search",
    "Möglich": "Possible",
    "Stufe": "Tier",
    "Die Werte dieses Uniques sind bei jedem Exemplar gleich.": "The values of this unique are the same on every copy.",
    "Welcher Modifier macht es teuer?": "Which modifier makes it expensive?",
    "Sucht je einmal ohne einen Wert, kostet {n} Prüfungen.": "Searches once without each value, uses {n} checks.",
    "Sucht einmal ohne den Wert, kostet 1 Prüfung.": "Searches once without the value, uses 1 check.",
    "Preis ohne einen der Werte": "Price without one of the values",
    "Am meisten kostet: {m}": "Costs the most: {m}",
    "Kein einzelner Wert macht es viel teurer.": "No single value makes it much more expensive.",
    "ohne {m}": "without {m}",
    "mit {m}": "with {m}",
    "gleich": "same",
    "Suche {a} von {b} …": "Search {a} of {b} …",
    "Klick auf eine Zeile: so suchen": "Click a line to search that way",
    "Vorher ab {p}. Geändert: {list}": "Before: from {p}. Changed: {list}",
    "Hier gestoppt, damit noch Prüfungen für deine Items übrig bleiben.": "Stopped here so that some checks are left for your items.",
    "Mit niedrigerer Stufe: {m}": "With a lower tier: {m}",
    "Niedrigere Stufen vergleichen ({n})": "Compare lower tiers ({n})",
    "Abgebrochen: {e}": "Stopped: {e}",
    "Trade-Seite": "Trade site",
    "Itemart": "Item type",
    "Modifier suchen": "Find modifier",
    "Auswahl geändert. Klick auf „Preise suchen“ für neue Preise.": "Selection changed. Click “Search prices” for new prices.",
    "+ Modifier hinzufügen": "+ Add modifier",
    "– Liste schließen": "– Close list",
    "Ohne verderbte Items": "No corrupted items",
    "Preise suchen": "Search prices",
    "Leeren": "Clear",
    "Kein Item mit diesem Namen gefunden.": "No item found with this name.",
    "Alle Arten": "Any kind",
    "Gemmenlevel": "Gem level",
    "ab": "from",
    "bis": "up to",
    "Stufe egal": "Any tier",
    "Unique": "Unique",
    "Präfixe": "Prefixes",
    "Suffixe": "Suffixes",
    "Verderbte Modifier": "Corrupted modifiers",
    "entweiht": "desecrated",
    "Diese Modifier kann das Item nicht haben, deshalb sind sie entfernt: {list}": "This item can't have these modifiers, so they were removed: {list}",
    "Kein passender Modifier. Dieses Item kann ihn nicht haben.": "No matching modifier. This item can't have it.",
    "Mehr Werte nimmt die Trade-Seite in einer Suche nicht an. Entferne erst einen Modifier.": "The trade site does not accept more values in one search. Remove a modifier first.",
    "Wähle zuerst ein Item oder eine Itemart.": "Choose an item or an item type first.",
    "Bitte nur Zahlen eingeben, z. B. 25 oder 7,5.": "Please enter numbers only, e.g. 25 or 7.5.",
    "Füge mindestens einen Modifier hinzu, sonst passt jedes Item dieser Art.": "Add at least one modifier, otherwise every item of this type matches.",
    "Lade Daten …": "Loading data …",
    "Im Spiel {key}: Maus auf dem Item oder im Remnant.\nEsc schließt die Anzeige.":
        "In game {key}: mouse over the item or inside the remnant.\nEsc closes the display.",
    "Bitte eine Zahl in Exalted eingeben, z. B. 1 oder 0,5. 0 schaltet die Empfehlung ab.":
        "Please enter a number in Exalted, e.g. 1 or 0.5. 0 turns the recommendation off.",
    "Verschrotten unter {v} ex.": "Scrap below {v} ex.",
    "Empfehlung abgeschaltet.": "Recommendation turned off.",
    "Hotkey ungültig: {e}. Beispiele: Ctrl+E, Ctrl+Shift+F, F4": "Invalid hotkey: {e}. Examples: Ctrl+E, Ctrl+Shift+F, F4",
    "Hotkey ist jetzt {key}.": "Hotkey is now {key}.",
    "Start fehlgeschlagen: {e}": "Startup failed: {e}",
    "Bereit. {n} Kurse geladen um {time}.": "Ready. {n} rates loaded at {time}.",
    "GeForce Now: Items von der Webseite holen": "GeForce Now: get items from the website",
    "Code": "Code",
    "Kopierte Items automatisch prüfen": "Check copied items automatically",
    "Item im Spiel mit Strg+Alt+C kopieren, der Preis erscheint hier.": "Copy an item in the game with Ctrl+Alt+C, the price shows up here.",
    "Tipp: Kopiere mit Strg+Alt+C statt Strg+C. Dann kommen Stufen und Wertebereiche mit, und die Auswahl wird genauer.":
        "Tip: copy with Ctrl+Alt+C instead of Ctrl+C. That includes tiers and value ranges and makes the selection more accurate.",
    "Link kopieren": "Copy link",
    "Neuer Code": "New code",
    "Den Link in GeForce Now im Browser von Steam öffnen und kopierte Items dort einfügen. Der Preis erscheint hier. Die Itemtexte laufen dafür kurz über derdiek.de.":
        "Open the link in the Steam browser inside GeForce Now and paste copied items there. The price shows up here. For this the item texts briefly pass through derdiek.de.",
    "Verbindung wird aufgebaut …": "Connecting …",
    "Wartet auf Items …": "Waiting for items …",
    "derdiek.de ist nicht erreichbar, neuer Versuch folgt.": "derdiek.de can't be reached, trying again soon.",
    "Link kopiert. In GeForce Now mit Strg+V einfügen.": "Link copied. Paste it in GeForce Now with Ctrl+V.",
    "Bereit, aber poe.ninja liefert gerade keine Kurse.": "Ready, but poe.ninja has no rates right now.",
    "Lade Kurse …": "Loading rates …",
    "Interner Fehler: {e}": "Internal error: {e}",
    "Unerwarteter Fehler: {e}": "Unexpected error: {e}",
    "Trade-Seite gesperrt, frei in {t}. Kurse und Scan gehen weiter.":
        "Trade site locked, free in {t}. Rates and scan still work.",
    "Bereit, die Trade-Seite ist wieder frei.": "Ready, the trade site is available again.",
    "Daten werden noch geladen, bitte gleich noch einmal.": "Data is still loading, please try again in a moment.",
    "Kurse werden noch geladen.": "Rates are still loading.",
    "Lese Bildschirm …": "Reading the screen …",
    "Kurse von {time}": "Rates from {time}",
    "Currency Exchange: {n} Preise eingeblendet.": "Currency Exchange: {n} prices shown.",
    "Scan fehlgeschlagen: {e}": "Scan failed: {e}",
    "LootScale läuft bereits.": "LootScale is already running.",
    # Hotkey-Fehler
    "leerer Hotkey": "empty hotkey", "unbekannte Taste: {k}": "unknown key: {k}",
    "Buchstaben und Ziffern brauchen Strg oder Alt": "letters and digits need Ctrl or Alt",
    "Ctrl+Alt+C nutzt das Spiel selbst zum Kopieren": "the game itself uses Ctrl+Alt+C for copying",
    "{key} ist schon von einem anderen Programm belegt. Bitte andere Taste wählen.":
        "{key} is already used by another program. Please choose another key.",
    # Overlay
    "Sofortkauf": "Instant buyout", "Sofortkauf + Handel": "Buyout + in person", "Alle (auch offline)": "Any (incl. offline)",
    "VERSCHROTTEN": "SCRAP", "EHER VERSCHROTTEN": "PROBABLY SCRAP", "ABWÄGEN": "CONSIDER SELLING",
    "hoch": "high", "mittel": "medium", "niedrig": "low", "Sicherheit {level}": "Confidence {level}",
    "T": "d", "Std": "h", "Min": "min", "neu": "new",
    "Abschlag": "Tolerance", "Suchen": "Search", "Web": "Web", "Qualität {q} %": "Quality {q}%",
    "nicht identifiziert": "unidentified", "Modifier": "Modifier", "Item": "Item", "Suche ab": "Search from",
    "Nicht zugeordnet: {list}": "Not recognised: {list}",
    "Limit, anklicken": "limit, click", "kein Preis": "no price", "Kein Preis": "No price",
    "ab {p}": "from {p}", "Mitte {p}": "median {p}",
    "Zuletzt geprüft": "Recently checked", "leeren": "clear",
    "Jetzt versuchen": "Try now", "Nächster Versuch in {t} möglich.": "Next try possible in {t}.",
    "Manchmal antwortet die Seite schon früher. Höchstens einmal pro Minute.":
        "Sometimes the site answers earlier. At most once per minute.",
    "Von der Trade-Seite gesperrt": "Locked by the trade site",
    "Vorsorgliche Pause, damit die Trade-Seite nicht sperrt": "Precautionary pause so the trade site does not lock you out",
    "Vorsorgliche Pause, weiter in {t}. Kurse und Scan gehen weiter.":
        "Precautionary pause, continuing in {t}. Rates and scan still work.",
    "Gespeichertes Ergebnis von {time} Uhr, keine neue Suche.": "Saved result from {time}, no new search.",
    "Danach mit {key} neu prüfen oder unter „Zuletzt geprüft“ anklicken.":
        "Afterwards check again with {key} or click it under “Recently checked”.",
    "Letztes Ergebnis zeigen": "Show last result", "Noch kein Item geprüft.": "No item checked yet.",
    "Frei in {t}": "Free in {t}", "Stapel mit {n}: {p}": "Stack of {n}: {p}",
    "Aktueller Kurs von poe.ninja pro Stück.": "Current poe.ninja rate per piece.",
    "Eine Preisspanne gibt es dort nicht.": "It has no price range.",
    "Zum Vergleich: {level} kostet {p}.": "For comparison: {level} costs {p}.",
    "Weder Kurs noch Marktangebote gefunden.": "Neither a rate nor market listings found.",
    "Keine vergleichbaren Angebote, also keine Empfehlung. Abschlag erhöhen oder unwichtige Modifier abwählen.":
        "No comparable listings, so no recommendation. Raise the tolerance or untick unimportant modifiers.",
    "Spanne {a} bis {b}": "Range {a} to {b}", "über 10000": "over 10000", "{n} Treffer, {desc}.": "{n} results, {desc}.",
    "Spanne der {n} günstigsten.": "Range of the {n} cheapest.", "Spanne aller Angebote.": "Range of all listings.",
    "{a} von {b} stehen seit über 3 Tagen, die Mitte zählt nur neuere.":
        "{a} of {b} listed for over 3 days, the median counts only newer ones.",
    "{a} von {b} stehen seit über 3 Tagen.": "{a} of {b} listed for over 3 days.",
    "Vorsicht: Das günstigste Angebot liegt weit unter den nächsten, evtl. Lockangebot.":
        "Careful: the cheapest listing is far below the next ones, possibly bait.",
    "Schon das günstigste ist seit {t} unverkauft. Realistisch ist vermutlich weniger.":
        "Even the cheapest has been unsold for {t}. The realistic price is probably lower.",
    "Mit allen Werten gibt es nur alte Angebote, ab {p} (seit {t}). Sie stehen oben, der Preis kommt von ähnlichen.":
        "With all values there are only old listings, from {p} (for {t}). They are at the top, the price comes from similar ones.",
    "Die mit allen Werten haben viel mehr DPS, ab {p}. Sie stehen oben, der Preis kommt von ähnlichen.":
        "Those with all values have much more DPS, from {p}. They are at the top, the price comes from similar ones.",
    "Kein Angebot hat alle Werte. Deins ist vermutlich mehr wert.": "No listing has all values. Yours is probably worth more.",
    "Ungültige Zahl bei: {m}": "Invalid number at: {m}",
    # Tooltip
    "{a} von {b} gesuchten Werten passen": "{a} of {b} searched values match", "Angebot": "Listing", "Dein Item": "Your item",
    "fehlt": "missing", "Weitere Werte": "Other values", "● = danach wird gesucht": "● = included in the search",
    "Klick auf ein Angebot: auf der Trade-Seite öffnen und dort kaufen": "Click a listing to open it on the trade site and buy it there",
    "Farbe: wie viele gesuchte Werte passen. Maus auf ein Angebot: Vergleich": "Color: how many of the searched values match. Hover over a listing to compare",
    # Preisliste und Scan
    "{p} / Stück": "{p} each", "kaum gehandelt": "rarely traded", "Marktangebot": "market listing", "Marktangebot, Level unbekannt": "market listing, level unknown", "kein Kurs": "no rate",
    "Belohnungen im Bild": "Rewards on screen", "Preisliste": "Price list",
    "Punkt = Sicherheit: grün hoch, gelb mittel, rot niedrig. Ausrüstung und Uniques haben hier keinen Kurs.":
        "Dot = confidence: green high, yellow medium, red low. Gear and uniques have no rate here.",
    "Das Spiel hat kein Item kopiert, und im Bild stehen keine bekannten Belohnungen. Maus ruhig auf dem Item lassen und noch einmal drücken.": "The game did not copy an item and there are no known rewards on screen. Keep the mouse still on the item and press again.",
    "Nichts erkannt": "Nothing recognised",
    "{n} Einträge, die 20 teuersten. Tippen zum Eingrenzen.": "{n} entries, showing the 20 most expensive. Type to filter.",
    "{n} Einträge.": "{n} entries.",
    "Die Windows-Texterkennung antwortet nicht.": "Windows text recognition is not responding.",
    "Windows-Texterkennung ist nicht installiert.": "Windows text recognition is not installed.",
    # Suche
    "Anfragelimit der Trade-Seite erreicht. Wieder frei in {t}.": "Trade site request limit reached. Free again in {t}.",
    "Daten ({name}) konnten nicht geladen werden: {e}": "Could not load data ({name}): {e}",
    "Zu viele Modifier für eine Suche ohne Anmeldung. Bitte einige abwählen.":
        "Too many modifiers for a search without login. Please untick some.",
    "Trade-Seite meldet Fehler {code}: {msg}": "Trade site reports error {code}: {msg}",
    "Trade-Seite nicht erreichbar: {e}": "Trade site unreachable: {e}",
    "alle gewählten Modifier": "all selected modifiers",
    "ohne Nebenwerte (Regeneration, Lichtradius usw.)": "without minor stats (regeneration, light radius etc.)",
    "mindestens {a} von {b} wichtigen Modifiern": "at least {a} of {b} important modifiers",
    "Warte {t} auf die Trade-Seite …": "Waiting {t} for the trade site …", "Suche: {desc} …": "Searching: {desc} …",
    "Suche …": "Searching …", "Lade Angebote …": "Loading listings …",
    "nur {n} Treffer": "only {n} results", "1 Modifier fehlt": "1 modifier missing", "{n} Modifier fehlen": "{n} modifiers missing",
    "ähnliche DPS, {desc}": "similar DPS, {desc}", "ähnliche DPS, Pflichtwerte dabei": "similar DPS, required values included",
    "ähnliche DPS, übrige Modifier egal": "similar DPS, other modifiers ignored", "Vergleichsitems stärker": "compared items are stronger",
    "ähnlicher Abwehrwert, {desc}": "similar defence, {desc}",
    "Die meisten Vergleichsitems haben viel höhere Abwehrwerte. Deins ist vermutlich weniger wert.": "Most of the compared items have much higher defences. Yours is probably worth less.",
    "Die meisten Vergleichswaffen haben viel mehr DPS. Deine ist vermutlich weniger wert.": "Most of the compared weapons have much higher DPS. Yours is probably worth less.",
    "Preise streuen stark": "prices vary widely", "meist alte Angebote": "mostly old listings",
    # Items
    "Kein PoE2-Item erkannt. Das Spiel muss auf Deutsch oder Englisch laufen.":
        "No PoE2 item recognised. The game must run in German or English.",
    "Item-Name fehlt im kopierten Text.": "The copied text has no item name.",
    "DPS gesamt": "Total DPS", "Physische DPS": "Physical DPS", "Elementare DPS": "Elemental DPS", "Rüstung": "Armour",
    "Ausweichen": "Evasion", "Energieschild": "Energy Shield", "Blockchance": "Block chance",
    "Summe Elementarwiderstände": "Total elemental resistance",
    "in DPS enthalten": "included in DPS", "in Abwehrwert enthalten": "included in defence",
    "in Spirit enthalten": "included in Spirit", "in Summe Ele-Res enthalten": "included in total ele res",
    "die {k} besten von {n} Werten": "the best {k} of {n} values",
    "mindestens {a} der {k} besten Werte": "at least {a} of the best {k} values",
    "nur nach dem Namen, Werte egal": "by name only, any values",
    "Pflicht": "required", ", Pflichtwerte immer dabei": ", required values always included",
    "nur nach den Pflichtwerten": "by required values only",
    "mindestens {a} von {k} gewählten Werten": "at least {a} of {k} selected values",
    "Modifier: Maximum erreicht, erst einen Haken entfernen": "Modifiers: maximum reached, untick one first",
    "fester Wert": "fixed value", "Salbung, austauschbar": "anointment, replaceable", "Rune, austauschbar": "rune, replaceable",
    "Skill der Basis": "base skill", "Basiswert": "base value",
}
LANGUAGES = {"Deutsch": "de", "English": "en"}
lang = "de"


def system_language():
    if sys.platform != "win32":
        code = next((v for k in ("LC_ALL", "LC_MESSAGES", "LANG") if (v := os.environ.get(k))), "")
        return "de" if code.startswith("de") else "en"
    import ctypes
    return "de" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x07 else "en"


def set_language(code):
    global lang
    lang = code if code in LANGUAGES.values() else system_language()


def t(text, **values):
    if lang == "en":
        text = EN.get(text, text)
    return text.format(**values) if values else text


def decimal(s):
    """Dezimaltrennzeichen: Komma im Deutschen, Punkt im Englischen."""
    return s.replace(".", ",") if lang == "de" else s
