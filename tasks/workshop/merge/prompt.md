# Überlappende Markierungen zusammenführen

Korrigiere `mergeRanges(ranges)` in `src/merge.js`. Die Suche markiert Textstellen als halboffene Intervalle [start, end). Die Eingabe darf unsortiert sein. Leere Intervalle und solche mit end < start entfallen. Fasse alle echten Überlappungen zusammen. Zwei Intervalle, die sich nur berühren, bleiben getrennt. Gib die Intervalle nach start sortiert zurück. Verändere die Eingabe auch bei verschachtelten Intervallen nicht.

Beispiel: `mergeRanges([[0, 3], [3, 5]])` ergibt `[[0, 3], [3, 5]]`.
