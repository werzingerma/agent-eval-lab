# Wiki Search · Leere Trefferlisten

Bei „F1-Score“ findet die Suche den Artikel über Klassifikation nicht. Der Artikel verwendet die Schreibweise „F1“. Diese Zuordnung steht schon in `data/expansion.json`.

Ergänze die Funktion `completeEmpty(engine, query, profile, ids)` in `src/release.js`. Die erste Spalte jeder Wörterbuchzeile enthält die Schreibweise für die zweite Suche. Die übrigen Einträge sind mögliche Eingaben.

- Behalte vorhandene Treffer in derselben Reihenfolge. Verändere die übergebene Liste nicht.
- Bei einer leeren Liste darfst du genau eine weitere Wortsuche mit `keywordSearch` ausführen. Die ganze Eingabe muss zu einer alternativen Schreibweise passen. Ignoriere Großschreibung und Leerraum am Rand.
- Verwende das übergebene Profil. Die Startseite zeigt höchstens drei Vorschläge.
- Gib `{ ids, alternative }` zurück. Setze `alternative` nur bei erfolgreichen zusätzlichen Treffern auf die verwendete Schreibweise. Sonst bleibt der Wert `null`.
- Verwende die vorhandenen Abhängigkeiten und ändere nur die genannte Datei.
