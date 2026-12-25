# Wie ich einen Entwurf prüfe

Wenn ich wissen will, ob eine Fehlermeldung hilft, brauche ich denselben Fehler als Ausgangspunkt. Deshalb speichere ich im [Feedback-Versuch](../experiments/feedback/README.md) den ersten Entwurf samt Chat. Scheitert ein öffentliches Beispiel, starte ich fünf Kopien davon. Jede bekommt genau einen Hinweis und einen weiteren Versuch.

![Der Python-Runner holt JavaScript von Ollama und lässt es in Docker mit Node.js prüfen. Nur die Vorschau geht als Feedback ins Modell. Python wertet die Abgabe getrennt aus.](assets/runner.svg)

## Wer sieht welche Daten?

Der [Python-Runner](../src/agentlab/runner.py) liest die [Aufgaben](../tasks/) und steuert den Ablauf. Die Schnittstelle zu [Ollama](../src/agentlab/ollama.py) läuft auf dem Host. Welchen Code das Modell lesen darf, hängt vom Versuch ab. Beim [Refactoring](../tasks/workshop/format/prompt.md) passt die Datei schon in die erste Nachricht. Bei der Wiki-Suche muss das Modell zum Beispiel das Wörterbuch erst anfordern.

Für die Vorschau verwende ich bei diesem Refactoring drei Aufrufe. Der erste probiert die neue Funktion `slug` aus, die anderen beiden rufen `anchor` und `path` auf. Je nach [Variante](../src/agentlab/feedback.py) sieht das Modell etwa nur die Meldung über einen Fehler oder alle drei Ergebnisse. Nach der Abgabe laufen die sieben eigentlichen Prüfungen. Dazu gehört auch, ob beide alten Funktionen die neue tatsächlich benutzen.

Das erste Beispiel aus der Aufgabenstellung zählt zur Wertung. Die beiden zusätzlichen Beispiele dienen nur als Hinweise. In den [Einzeltabellen](../experiments/feedback/comparison.md) kann ich nachsehen, ob die Korrektur auch bei den Fällen geholfen hat, die im Chat gar nicht vorkamen.

## Warum die Wiki-Suche zweimal in Docker startet

Angenommen, ich ändere für „F1-Score“ einfach das Wörterbuch. Die Suche findet den Artikel, aber beim nächsten Versuch startet auch `noop` mit meinem geänderten Wörterbuch. Dann hätte ich ausgerechnet der Kontrolle, die gar nichts tut, den Fehler schon vorher behoben.

Für diese Aufgabe darf deshalb nur `src/release.js` in die Prüfung übernommen werden.

Für jede der [drei bekannten Lösungen](../experiments/wiki-search/README.md) starte ich im Docker-Modus zwei kurzlebige Container. Die Vorschau für ein Modell läuft bei Bedarf separat.

1. **Lösung erstellen.** Der erste Container bekommt sechs Dateien, die [Aufgabe](../tasks/wiki-search/001-alias-fallback/prompt.md) und die ausgewählte Skriptänderung. Bei `noop` bleibt die Datei unverändert. Python liest die Lösungsdatei zurück und speichert bei Änderungen einen Diff.
2. **Lösung ausführen.** Der zweite Container startet wieder mit dem ursprünglichen Stand. Python ersetzt nur die Lösungsdatei und übergibt die Testeingaben. Node führt [zwölf gezielte Fälle](../tasks/wiki-search/001-alias-fallback/checks/contract.json) aus und liefert für 298 Suchanfragen die ersten fünf Treffer in ihrer Reihenfolge zurück.

Die Auswertung mache ich in [Python](../src/agentlab/grading.py). Die erwarteten Treffer bleiben dort. Ein Detail bei den zwölf Fällen finde ich wichtig. Wenn die Suche schon Treffer hat, prüfe ich auch die übergebene Liste nach dem Aufruf. Eine Funktion kann das richtige Ergebnis zurückgeben und gleichzeitig die ursprüngliche Reihenfolge im Aufrufer kaputtmachen.

Beide Container teilen sich ein Zeitbudget von 30 Sekunden. Jeder bekommt maximal eine CPU, 256 MiB RAM und 64 Prozesse bzw. Threads. Das [Arbeitsverzeichnis](../src/agentlab/sandbox.py) liegt in einem 16 MiB großen tmpfs. Das Root-Dateisystem ist schreibgeschützt. Es gibt keinen eingebundenen Projektordner und außer Loopback kein Netzwerk. Bei einem Abbruch versucht der Runner, den betroffenen Container anhand seines eindeutigen Namens zu entfernen. Ein Timeout zählt als Lauffehler.

Ohne `--runtime docker` laufen die bekannten Skripte weiterhin lokal in getrennten temporären Verzeichnissen mit meinen Benutzerrechten. Dort gilt nur das Zeitlimit. Wenn ich Docker ausdrücklich angebe und die Engine oder das Image fehlt, bricht der Start ab.

## Was im Bericht steht

In `runs/` liegen die lokalen Ergebnisse. Für einen Fehler suche ich zuerst im Protokoll nach der letzten Antwort und öffne dann den Patch. Beim [falschen Zugriff auf das Wörterbuch](../experiments/wiki-search/README.md#der-erste-abgegebene-patch) sieht man dort auch den nächsten Fehler, zu dem der Test gar nicht mehr gekommen ist.

Die Testfälle stehen öffentlich im Repository. Eine Lösung könnte sich die Antworten merken. Außerdem läuft der Lösungscode im selben Node-Prozess wie die Abfragen und könnte dessen Ausgabe manipulieren. Für beliebige fremde Patches würde ich diesen Aufbau deshalb noch nicht verwenden.

[Installation und Tests](setup.md) · [Zurück zum Projekt](../README.md)
