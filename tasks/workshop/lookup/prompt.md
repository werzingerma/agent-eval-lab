# Wiederholte Scans beim Nachladen von Treffern

Optimiere `lookup(rows, ids)` in `src/lookup.js`. Die Suche liefert IDs, die Oberfläche braucht die Titel in genau dieser Reihenfolge. IDs können mehrfach vorkommen. Für fehlende IDs steht null im Ergebnis. Bei doppelten IDs in rows gewinnt die erste Zeile. Jede Zeile hat eine ganzzahlige id und einen title als String. Ändere die Eingaben nicht.

Bei vielen Anfragen liest find dieselben Zeilen immer wieder. Für alle IDs zusammen darf die Funktion höchstens rows.length Zugriffe auf Arrayelemente von rows benötigen. Zugriffe auf length zählen nicht.

Beispiel: `lookup([{id: 1, title: "A"}], [1, 1])` ergibt `["A", "A"]` mit höchstens einem Zugriff.
