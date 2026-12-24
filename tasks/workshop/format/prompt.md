# Doppelte URL-Formatierung entfernen

Extrahiere in `src/format.js` die gemeinsame Logik von anchor und path in die exportierte Funktion `slug(text)`. Verwende für alle drei Funktionen benannte Funktionsdeklarationen (export function). Beide Aufrufer sollen ihren Namensteil direkt aus slug beziehen. Behalte das bisherige Verhalten auch bei mehreren Leerzeichen bei.

Beispiel: `slug(" A B ")` ergibt `"a-b"`.
