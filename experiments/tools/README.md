# Hilft der richtige Import beim Lösen der Aufgabe?

Beim [Vergleich der Korrekturschleifen](../retries/README.md) sind mir zwei Dinge aufgefallen. Die Modelle haben Module importiert, die es gar nicht gibt. Und sie haben dieselbe kaputte Lösung manchmal mehrfach abgegeben. Diesmal wollte ich zwei Fragen getrennt beantworten. Kann ich solche Fehler erkennen, bevor der Code läuft? Und hilft die Rückmeldung dem Modell dabei, die Suche zu reparieren?

## Was der Parser schon vorher sieht

Ich habe die 15 abgegebenen Dateien aus den Patches rekonstruiert und ihre SHA-256-Prüfsummen mit den damaligen Protokollen verglichen. Da zwei Paare identisch sind, bleiben 13 verschiedene Dateien. Ich habe sie nur geparst. Keine der alten Lösungen wurde dafür ausgeführt.

| Ursprüngliches Ergebnis | Mit statischem Befund | Ohne Befund |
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

Für den [neuen Durchlauf](https://github.com/werzingerma/agent-eval-lab/actions/runs/51477932758) ist jedes Modell zweimal angetreten. `iterate` bekommt wie zuvor bis zu drei Rückmeldungen zum öffentlichen Beispiel. Bei `tools` prüft der Runner vorher den Code und liefert bei Bedarf passende Funktionssignaturen oder einen neuen Chat mit Quellausschnitten. Beide Varianten haben höchstens vier Entwürfe.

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

[Messdaten aus den Berichten und Protokollen](comparison.json) · [Code zum Messzeitpunkt](https://github.com/werzingerma/agent-eval-lab/tree/ce5337b56888f3aa13d15b3b4e599d0e57be4539) · [Vergleich selbst starten](#selbst-ausprobieren)

## Wie der Agent an die richtige Signatur kommt

Bei den [wiederholten Korrekturen](../retries/README.md) hat ein Modell viermal hintereinander versucht, eine Datei namens `profiles.js` zu laden. Die Fehlermeldung hat ihm jedes Mal gesagt, dass es die Datei nicht gibt. Was mir an der Stelle gefehlt hätte, ist der Hinweis, wo `profiles` tatsächlich definiert ist.

Dafür habe ich `tools` eingebaut. Sie beginnt wie `iterate`. Das Modell wählt Dateien aus und schreibt den ersten Entwurf. Erst danach greift der Runner ein.

### Was der Agent zu sehen bekommt

Ein [kleines JavaScript-Modul](../../src/agentlab/diagnostics.mjs) liest den Entwurf mit Acorn, ohne ihn auszuführen. Es prüft die Syntax, die statischen Importpfade, die angeforderten Exporte und die Angabe des Typs bei JSON-Imports. Dann sucht es nach Namen aus der Aufgabe und dem Entwurf in den freigegebenen Quelldateien. Bei `profiles` und `keywordSearch` kommen zum Beispiel diese Hinweise zurück.

```js
import { profiles } from './search.js'
import { keywordSearch } from './keyword.js' // function keywordSearch(engine, query, profile = 'full')
```

Das zweite Beispiel finde ich besonders hilfreich. Auch bei richtigem Pfad kann ich die Suche falsch aufrufen, etwa wenn ich direkt mit der Suchanfrage anfange und den Index vergesse.

Bei einem Fehler bekommt das Modell die Diagnose und passende Deklarationen. Ein Entwurf, der die statische Prüfung besteht, darf das öffentliche Beispiel ausprobieren, solange noch eine Korrektur möglich ist. Die letzte Fassung wird ebenfalls statisch geprüft. Ist sie fehlerhaft, übernimmt der Runner die jüngste Fassung ohne statischen Befund, sofern es eine gibt. Die endgültige Bewertung läuft immer getrennt.

### Wenn der Agent denselben Fehler wiederholt

Die [Korrekturschleife](../../src/agentlab/coding.py) merkt sich Prüfsummen und Fehlermeldungen für genau einen Versuch. Bei identischem Code kann sie das Prüfergebnis wiederverwenden. Bei einer Wiederholung startet sie für die nächste Korrektur einen frischen Chat. Die Aufgabe bleibt gleich. Hinzu kommen kurze Quellausschnitte und die Diagnose. Wenn nach dem Neustart erneut eine bekannte Fassung auftaucht, bricht der Runner die Schleife ab.

Im JSON-Bericht des Vergleichs stehen die Ereignisse unter `tool_events`. Bei `diagnose` sehe ich die Beanstandungen und gefundenen Namen. `duplicate` markiert eine bekannte Fassung. Bei `restart` steht der Grund für den neuen Chat. Die Prüfsumme unter `submit` zeigt, welche Fassung wirklich bewertet wurde.

Der Abgleich ist auf die Module dieser Aufgabe zugeschnitten. Er prüft beispielsweise keine dynamischen Imports und kann auch nicht erkennen, ob eine Funktion die richtigen Treffer zurückgibt. Dafür brauche ich weiterhin die zwölf Verhaltensprüfungen und 298 Suchlisten.

## Selbst ausprobieren

[Python-Umgebung, Docker und Ollama einrichten](../../docs/setup.md#mit-einem-lokalen-modell)

```sh
docker build -t agentlab-node:local .
agentlab compare --model qwen2.5-coder:3b --strategy iterate --strategy tools --repeat 1 --agent-seconds 600
```

Auf [GitHub](https://github.com/werzingerma/agent-eval-lab/actions/workflows/model.yml) führt **Run workflow → tools** diesen Vergleich mit allen drei Modellen aus. Pro Variante sind vier Entwürfe und insgesamt 600 Sekunden für die Arbeit am Code erlaubt. Auch ein Neustart zählt zu diesem Budget. Für die Schlussprüfung bleiben 30 Sekunden. Der Workflow `strategies` wiederholt weiterhin die fünf Varianten aus dem [ersten Vergleich](../retries/README.md). Lokal nimmt `--all-strategies` auch `tools` mit.

[Alle Versuche](../../README.md#versuche) · [Umgebung einrichten](../../docs/setup.md)
