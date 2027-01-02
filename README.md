# LootScale – PoE2 Price Checker

Free price checker for Path of Exile 2 on Windows. Point at an item, press Ctrl+E, read the price. No login, no ads.

- **Download and guide:** https://derdiek.de/poe2/en/price-checker/ (deutsch: https://derdiek.de/poe2/price-checker/)
- **What it does:** copies the item under the mouse, reads the screen once per key press, and gets prices from pathofexile.com
  and poe.ninja. It does not read the game's memory and sends no item data to derdiek.de unless you turn on the GeForce Now link. It only asks there for new versions
  (can be turned off) and downloads an update when you click the button.
- **Run it from source:** Python 3.11 or newer on Windows, no extra packages. Double-click `start.bat`.
- **Build the exe yourself:** `build.bat` (uses PyInstaller).
- **Linux (test version):** `build-linux.sh` builds it. It checks items you copy with Ctrl+Alt+C and items from the GeForce Now link,
  without the in-game hotkey and screen reading. See [LINUX.txt](LINUX.txt).

## License
Copyright (C) 2026 derdiek

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License,
version 3, as published by the Free Software Foundation. It comes without any warranty. See [LICENSE](LICENSE).
If you pass on a changed version, you have to share its source code under the same license.

The item, stat and currency lists in `pricecheck/seed` and the sample items in `tests/corpus.json` come from the official trade site.
They belong to Grinding Gear Games and are not covered by this license.

Not affiliated with or endorsed by Grinding Gear Games.

---

Preise für Path-of-Exile-2-Items per Hotkey, ohne Anmeldung. Läuft unter Windows mit Python ab 3.11, ohne Zusatzpakete.

## Start
`start.bat` doppelklicken. Das Spiel muss auf Deutsch oder Englisch und im Fenster- oder randlosen Modus laufen.

| Taste | Wirkung |
|---|---|
| Strg+E | Item unter der Maus prüfen. Liegt dort keines, Belohnungen im Bild lesen (z. B. Remnant mit offener Liste). Im Currency Exchange: Kurs an jedes Item schreiben, in der meistgehandelten Währung |
| Esc | Fenster schließen |

Strg+E lässt sich im Hauptfenster ändern. Die Tasten sind nur aktiv, wenn das Spiel im Vordergrund ist.

Fenster lassen sich oben am Titel verschieben und erscheinen danach immer dort. Ein Doppelklick auf den Titel stellt die
automatische Position neben dem Inventar wieder her.

Mehrere Items hintereinander: einfach mit Strg+E weitergehen, ohne auf das Ergebnis zu warten. Unter „Zuletzt geprüft“
sammeln sich die Preise, ein Klick zeigt die Einzelheiten.

## So wird gesucht
1. Alle Modifier werden gelesen und mit Abschlag (Standard 10 %) gesucht.
2. Zuerst sucht das Tool mit allen Werten. Gelockert wird nur, wenn es so kein Angebot gibt oder alle seit über 3 Tagen stehen:
   dann dürfen 1, 2 oder 3 wichtige Modifier fehlen. Was ganz passt, steht trotzdem oben. Haben bei Waffen alle passenden
   Angebote viel mehr DPS, sucht es zusätzlich nach ähnlicher DPS. Das Fenster nennt die verwendete Stufe.
3. Elementarwiderstände zählen als Summe. Bei Waffen zählt die DPS (bei gemischtem Schaden stehen gesamt, physisch und elementar da, gesucht wird mit dem Hauptwert), bei Rüstungen der Abwehrwert (mit 20 % Qualität).
4. Bei Uniques zählen nur Modifier mit Wertebereich, feste Werte sind abgewählt.
5. Runen, Salbungen und Basiswerte sind abgewählt, lassen sich aber anhaken. Danach „Suchen“ drücken.
6. Nicht korrumpierte Items werden nur mit nicht korrumpierten verglichen.

Angezeigt werden Mindestpreis, Spanne und mittleres Angebot der bis zu 20 günstigsten Treffer (geladen werden davon höchstens 10, gleichmäßig verteilt). Es sind Angebotspreise,
keine Verkaufspreise.

Liegt die Mitte unter 1 ex (im Hauptfenster einstellbar, 0 = aus), empfiehlt das Tool „Verschrotten“, sonst „Abwägen“. Nach einer
gelockerten Suche heißt es „Eher verschrotten“, weil das eigene Item besser sein kann als die Vergleichsitems.

Die Sicherheit (hoch, mittel, niedrig) sinkt bei wenigen Treffern, fehlenden Modifiern, stark streuenden Preisen und alten
Angeboten. Bei Kursen zählt die gehandelte Menge.

Angebote, die seit über 3 Tagen stehen, sind vermutlich zu teuer. Sie erscheinen grau und zählen nicht für die Mitte, sofern
es mindestens 3 neuere gibt. Ist schon das günstigste so alt, weist das Tool darauf hin.

## Grenzen
- Die Trade-Seite erlaubt pro IP rund 30 Suchen in 5 Minuten und 300 in 6 Stunden. Ein Item braucht 1 bis 3 Suchen und einen Abruf. Zusammen erlaubt sich das Tool höchstens 28 Anfragen in 5 Minuten.
  Andere Preis-Tools zählen mit.
- Währung, Runen usw. kommen von poe.ninja (Laden beim Start, danach alle 30 Minuten) und zeigen einen Kurs statt einer Spanne.

Kein offizielles Tool, nicht mit Grinding Gear Games verbunden.

## Tests
`python tests/corpus_check.py` prüft die Modifier-Zuordnung an 130 echten Angeboten.
`python tests/compare_check.py` prüft den Tooltip-Vergleich an denselben Angeboten.  
`python tests/limit_check.py` prüft Anfragelimit und Sperren mit nachgebauten Antworten.  
`python tests/hotkey_check.py` prüft, dass ein Tastendruck nur einmal auslöst.  
`python tests/i18n_check.py` prüft, ob alle Texte übersetzt sind (`pricecheck/i18n.py`).  
`python tests/network_check.py` prüft langsame und gestörte Verbindungen, `python tests/scan_check.py` die Belohnungsliste.  
`python tests/german_check.py` prüft den deutschen Spielclient mit nachgebauten Texten. Die Zuordnung `pricecheck/seed/de.json`
baut `tools/build_de.py` aus der Trade-API und den Sprachdaten von
[Exiled Exchange 2](https://github.com/Kvan7/Exiled-Exchange-2) (MIT License, siehe `THIRD-PARTY.txt`).

`python tests/budget_check.py` prüft den Verbrauch je Item mit einem nachgebauten Markt.

`python tests/live_check.py 3 25 42` führt echte Suchen aus.

## Webversion

`web/` ist eine Seite für den Browser: kopiertes Item einfügen, mit einem Code ans Programm auf einem anderen PC schicken oder die fertige Suche auf der Trade-Seite öffnen.
Namen, Itemarten und gültige Modifier gibt es nur in der Item-Suche des Programms (`pricecheck/finder.py`). Deren Listen `tools/names.json` und `tools/mods.json` entstehen mit
`python tools/build_mods.py <Ordner RePoE> <Ordner Uniques>` aus den Daten von [RePoE](https://github.com/repoe-fork/poe2) und [Path of Building](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2) (beide MIT) und muss nach größeren Patches neu gebaut werden. `python tests/mods_check.py` prüft sie an echten Angeboten.
Die Webseite fragt selbst keine Preise ab. `python tools/build_web.py [Zielordner]` baut die Daten, `python tests/web_check.py` (braucht Node) vergleicht sie mit dem Programm.
