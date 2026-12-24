# Suchfilter in Links speichern und wiederherstellen

Links zu einer Suche sollen mehrere Filter speichern. Ändere beide Module. In `src/encode.js` gibt `encodeTags(tags)` einen Querystring ohne Fragezeichen zurück. Verwende pro Eintrag den Schlüssel tag und das Format von URLSearchParams. In `src/decode.js` liest `decodeTags(query)` alle tag-Werte in Reihenfolge aus. Ignoriere fremde Schlüssel. Leere Strings, Kommas und doppelte Werte sind gültig. Ändere die Eingaben nicht.

Beispiel: `encodeTags(["AI", "C++"])` ergibt `"tag=AI&tag=C%2B%2B"`.
