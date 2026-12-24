# Hilft der richtige Import beim Lösen der Aufgabe?

In [Phase 05](../phase-05/README.md) sind mir zwei Dinge aufgefallen. Die Modelle haben Module importiert, die es gar nicht gibt. Und sie haben dieselbe kaputte Lösung manchmal mehrfach abgegeben. Diesmal wollte ich zwei Fragen getrennt beantworten. Kann ich solche Fehler erkennen, bevor der Code läuft? Und hilft die Rückmeldung dem Modell dabei, die Suche zu reparieren?

## Was der Parser schon vorher sieht

Ich habe die 15 abgegebenen Dateien aus Phase 05 aus den Patches rekonstruiert und ihre SHA-256-Prüfsummen mit den damaligen Protokollen verglichen. Da zwei Paare identisch sind, bleiben 13 verschiedene Dateien. Ich habe sie nur geparst. Keine der alten Lösungen wurde dafür ausgeführt.

| Ergebnis in Phase 05 | Mit statischem Befund | Ohne Befund |
| --- | ---: | ---: |
| Abbruch beim Laden oder Ausführen | 12 | 1 |
| Beide Testgruppen vollständig durchlaufen | 0 | 2 |

Bei der einen übersehenen Abgabe war der JSON-Import korrekt. Erst beim Aufruf von `data.expansion.find(...)` ging etwas schief. Das Wörterbuch ist ein Array. Ob ein bestimmtes Feld im eingelesenen Objekt existiert, prüft der Parser hier nicht.

Die 12 Treffer sind ein Rückblick auf bekannte Fehler. Genau diese Fälle habe ich beim Bau der Werkzeuge vor Augen gehabt. Wie gut die Prüfung mit einem anderen Repository zurechtkommt, ist damit noch offen.

Den [Test mit den archivierten Entwürfen](../../tests/test_tools.py) kann ich nach der Installation aus dem Projektverzeichnis wiederholen.

```sh
npm ci --ignore-scripts
python -m pytest -q tests/test_tools.py -k archived
```

[Alte Abgaben als JSON-Daten](drafts.json) · [Fehlermeldungen damals und heute](replay.json)

## Was die Modelle mit den Hinweisen gemacht haben

Für den [neuen Durchlauf](https://github.com/werzingerma/agent-eval-lab/actions/runs/51477932758) ist jedes Modell zweimal angetreten. `iterate` bekommt wie in Phase 05 bis zu drei Rückmeldungen zum öffentlichen Beispiel. Bei `tools` prüft der Runner vorher den Code und liefert bei Bedarf passende Funktionssignaturen oder einen neuen Chat mit Quellausschnitten. Beide Varianten haben höchstens vier Entwürfe.

| Modell | Bisherige Schleife | Mit Werkzeugen |
| --- | --- | --- |
| Qwen2.5-Coder 1.5B | 0/12 und 291/298 | Falsches Argument beim Indexaufbau |
| Qwen2.5-Coder 3B | 6/12 und 291/298 | Zugriff auf ein fehlendes Feld |
| Qwen2.5 3B | Fehler beim JSON-Import | `keywordSearch` doppelt deklariert |

Keine der sechs Abgaben löste die Aufgabe. Ohne Werkzeuge lief der Code zweimal durch beide Testgruppen, mit Werkzeugen kein einziges Mal. Die beiden Zahlen stehen für die Verhaltensprüfungen und die Suchlisten. Bei einem Abbruch gibt es keine vollständigen Punktzahlen.

### Eine gültige Datei kann immer noch abstürzen

Beim kleinen Coder-Modell kam zweimal `documents is not iterable` zurück. Nach dem Neustart fehlte der Export von `completeEmpty`. Der Runner griff deshalb auf den zweiten Entwurf zurück. Dessen Importe stimmten, aber beim Aufruf von `buildIndex(engine)` bekam die Funktion eine Suchmaschine, obwohl sie [eine Liste von Dokumenten erwartet](../../tasks/wiki-search/001-alias-fallback/fixture/src/search.js).

Bei der größeren Coder-Variante half der erste Hinweis tatsächlich beim JSON-Import. Danach tauchte wieder das falsche Feld `data.expansion` auf. Der dritte Entwurf wiederholte den zweiten. Nach dem Neustart stand im letzten Entwurf diese Zeile.

```js
const expandedQuery = data.expansion[query] || query
```

Der Rückfall auf `query` kommt gar nicht zum Zug. Schon der Zugriff auf `[query]` schlägt fehl, weil `data.expansion` den Wert `undefined` hat.

### Vier verschiedene Entwürfe, vier Fehler

Die allgemeine Variante von Qwen2.5 hat mit Werkzeugen vier unterschiedliche Fassungen geschrieben. Zuerst verlangte sie unter anderem die privaten Funktionen `nearby` und `settings` als Exporte. Später deklarierte sie Funktionen doppelt. Der Parser fand in jedem Entwurf einen Fehler. Als das Budget verbraucht war, gab es keine statisch gültige Fassung, auf die der Runner hätte zurückgreifen können. Die letzte Abgabe scheiterte auch in der getrennten Bewertung.

Über alle drei Modelle hinweg gab es bei `iterate` vier Wiederholungen unter neun Korrekturen und bei `tools` zwei unter neun. Dafür zähle ich jeden Entwurf, der innerhalb desselben Versuchs schon einmal vorkam. Beim allgemeinen Modell stieg die Zahl der Ausgabetokens von 715 auf 1.833. Mehr verschiedene Entwürfe allein haben hier wenig gebracht.

## Was ich beim nächsten Vergleich ändern würde

Pro Kombination gab es nur einen Versuch. Die beiden Varianten jedes Modells haben dieselben Dateien ausgewählt, aber schon die ersten Entwürfe hatten unterschiedliche Prüfsummen. Zu diesem Zeitpunkt hatte der Runner noch gar keine Diagnose zurückgegeben. Beim nächsten Mal würde ich denselben ersten Entwurf samt Chatverlauf speichern und beide Varianten von dort aus starten.

Die Modelle liefen auf getrennten Linux-Runnern, jeweils zuerst `iterate`, dann `tools`. Die Zeit enthält auch mögliche Ladezeiten. Alle sechs Versuche liefen ohne technische Lauffehler. Die Zeiten geben deshalb einen Eindruck vom Aufwand dieses Durchlaufs, erlauben aber keinen zuverlässigen Geschwindigkeitsvergleich.

[Messdaten aus den Berichten und Protokollen](comparison.json) · [Code zum Messzeitpunkt](https://github.com/werzingerma/agent-eval-lab/tree/ce5337b56888f3aa13d15b3b4e599d0e57be4539) · [Vergleich selbst starten](../../README.md#phase-06--was-hilft-bei-einem-falschen-import)
