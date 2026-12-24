# Seitenzahl bei voller letzter Seite

Die Suche zeigt bei genau 20 Treffern und 10 pro Seite eine leere dritte Seite. Repariere `pageCount(total, size)` in `src/page.js`. Die Funktion liefert die Anzahl benötigter Seiten. Bei null Treffern sind es null Seiten. Beide Parameter sind ganze Zahlen, total ist nicht negativ und size ist positiv.

Beispiel: `pageCount(20, 10)` ergibt `2`.
