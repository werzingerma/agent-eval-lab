# Wie oft ändert eine Korrektur den Code?

Für die [Wiki-Suche](../../tasks/wiki-search/001-alias-fallback/prompt.md) habe ich drei Modelle mit jeweils fünf Strategien ausprobiert. Jeder Versuch begann mit einer leeren Implementierung. Die Modelle sollten bei einer Suche nach „F1-Score“ das Wörterbuch verwenden und mit „F1“ weitersuchen.

**Keine der 15 Abgaben löste die Aufgabe.** Zwei Funktionen liefen durch beide Testgruppen. Die übrigen 13 Abgaben scheiterten schon beim Laden oder Ausführen des Codes. Alle 15 Versuche konnten ausgewertet werden.

| Strategie | Qwen2.5-Coder 1.5B | Qwen2.5-Coder 3B | Qwen2.5 3B |
| --- | --- | --- | --- |
| Direkt schreiben | 1/12 · 291/298 | JSON-Import | Modul fehlt |
| Dateien lesen | Doppelte Deklaration | JSON-Import | JSON-Import |
| Einmal korrigieren | Modul fehlt | Zugriff auf `undefined` | Syntaxfehler |
| Bis zu dreimal korrigieren | Modul fehlt | 6/12 · 291/298 | Syntaxfehler |
| Vorher planen und bis zu dreimal korrigieren | Modul fehlt | Syntaxfehler | Syntaxfehler |

Die erste Zahl zählt die Verhaltensprüfungen, die zweite die richtigen Suchlisten. Bei einem Fehler im Code fehlen die Punktzahlen. „JSON-Import“ bezeichnet hier das fehlende Importattribut für JSON. Die genauen Meldungen stehen in den [Messdaten](comparison.json).

## Was nach der Fehlermeldung passiert ist

Ich habe die Prüfsummen aller Entwürfe innerhalb eines Versuchs verglichen. **13 von 21 Korrekturen** haben eine bereits vorhandene Fassung wiederholt. Dafür zähle ich jeden Entwurf ab dem zweiten, dessen Prüfsumme vorher im selben Versuch schon vorkam. Das gilt auch, wenn dazwischen eine andere Fassung stand.

| Modell | Bis zu drei Korrekturen | Mit Plan und bis zu drei Korrekturen |
| --- | --- | --- |
| Qwen2.5-Coder 1.5B | A → B → A → B | A → A → A → A |
| Qwen2.5-Coder 3B | A → B → C → C | A → A → A → A |
| Qwen2.5 3B | A → B → B → B | A → B → B → B |

Jede Zelle beginnt wieder bei A. In allen sechs Versuchen war die vierte Fassung schon einmal da. Der Vergleich zwischen einer und drei Korrekturen ist hier besonders praktisch. Bei jedem Modell waren die ersten beiden Entwürfe dieser beiden Varianten identisch.

### Vier Entwürfe, zwei verschiedene Dateien

Bei Qwen2.5-Coder 1.5B war der zweite Entwurf nach der ersten Fehlermeldung anders. Die Prüfsummen aus dem Protokoll zeigen, was passiert ist.

| Entwurf | Anfang der Prüfsumme | Rückmeldung |
| --- | --- | --- |
| 1 | `99289ae9` | `profiles.js` fehlt |
| 2 | `8680eef0` | `profiles.js` fehlt |
| 3 | `99289ae9` | `profiles.js` fehlt |
| 4 | `8680eef0` | gleicher Fehler in der Schlussprüfung |

Das Modell ist zwischen zwei Fassungen hin und her gewechselt. Mit einer Korrektur hat es dieselbe Datei abgegeben wie mit drei. Die zusätzlichen Aufrufe haben die Ausgabe von 232 auf 450 Tokens erhöht. Die Profile stehen in [search.js](../../tasks/wiki-search/001-alias-fallback/fixture/src/search.js). In beiden Versuchen hat das Modell nur `german.js` angefordert.

### Der Fehler ist weg. Die Suche auch.

Bei Qwen2.5-Coder 3B ist der erste Entwurf von `feedback` und `iterate` identisch. Beim Laden der JSON-Datei fehlt die Angabe `with { type: 'json' }`. Nach dem ersten Hinweis funktioniert der Import. Danach scheitert der Zugriff auf `data.expansion.find(...)`, weil [das Wörterbuch](../../tasks/wiki-search/001-alias-fallback/fixture/data/expansion.json) selbst schon ein Array ist.

Im dritten Entwurf taucht vor dem Zugriff diese Abfrage auf.

```js
if (!data.expansion) {
  return { ids, alternative: null };
}
```

Der Fehler tritt jetzt nicht mehr auf. Allerdings ist die Bedingung für jede Anfrage wahr. Selbst bei einer leeren Liste verlässt die Funktion den Code, bevor sie eine zweite Suche starten kann. Das öffentliche Beispiel schlägt wieder fehl. Der vierte Entwurf ist identisch mit dem dritten.

Die Schlussprüfung liefert **6 von 12 Verhaltensprüfungen und 291 von 298 Suchlisten**. Das sieht bei den Suchlisten ziemlich gut aus. In beiden Gruppen scheitern aber exakt dieselben Fälle wie bei [`noop`](../../tasks/wiki-search/001-alias-fallback/task.yaml), der unveränderten Ausgangsfunktion.

## Grenzen des Vergleichs

Pro Kombination gibt es einen Versuch mit derselben Aufgabe, Temperatur 0 und Seed 42. Auch mit derselben Anweisung können sich die ersten Entwürfe unterscheiden. Beim kleinen Modell hat `inspect` beispielsweise die Datei `search.js` ausgewählt, `feedback` dagegen `german.js`. Aus diesen beiden Abgaben kann ich den Einfluss der Fehlermeldung allein nicht ablesen.

Die fünf Strategien liefen pro Modell nacheinander in jeweils einem neuen Chat. Für jedes Modell gab es einen eigenen Linux-Runner. Ladezeiten und bereits im Speicher liegende Modelldaten können die Dauer beeinflussen. Die Zeiten sind für diesen Lauf dokumentiert. Für einen Geschwindigkeitsvergleich würde ich die Startbedingungen vereinheitlichen und die Reihenfolge wechseln.

Als Nächstes würde ich eine einfache Regel testen. Sobald ein Entwurf mit demselben Fehler zum zweiten Mal auftaucht, fordert der Agent gezielt eine weitere Datei an. Bei dem fehlenden `profiles.js` wäre zum Beispiel die Suche nach dem tatsächlichen Export von `profiles` interessant.

[Workflow-Lauf](https://github.com/werzingerma/agent-eval-lab/actions/runs/51346917154) · [Code zum Messzeitpunkt](https://github.com/werzingerma/agent-eval-lab/tree/63a93ad897845e3ac3320258cb187ded66f34d40) · [Daten aus den drei Berichten und Protokollen](comparison.json) · [Selbst ausprobieren](#selbst-ausprobieren)

## Wann höre ich mit der Korrektur auf?

Beim [Modellvergleich](../models/README.md) hat jedes Modell den Fehlerbericht zu „F1-Score“ bekommen und durfte einmal nachbessern. Am Ende hatte ich drei kaputte Lösungen. Aber waren die ersten Entwürfe vielleicht besser? Und was passiert, wenn ich das Modell nach dem zweiten Fehler weiterarbeiten lasse?

| Strategie | Was vor der Abgabe passiert | Max. Entwürfe |
| --- | --- | ---: |
| `direct` | Das Modell bekommt die Aufgabe und den Inhalt der zu ändernden Datei. | 1 |
| `inspect` | Es darf zusätzlich bis zu drei Dateien aus dem Snapshot auswählen und lesen. | 1 |
| `feedback` | Das öffentliche Beispiel läuft einmal. Bei einem Fehler darf das Modell nachbessern. | 2 |
| `iterate` | Der Runner wiederholt den Test nach einer Korrektur, solange noch ein weiterer Entwurf erlaubt ist. | 4 |
| `plan` | Wie bei `iterate`, zusätzlich schreibt das Modell vor dem ersten Entwurf bis zu drei kurze Umsetzungsschritte auf. | 4 |

Bei `inspect` und `feedback` vergleiche ich zuerst die Prüfsummen der ersten Entwürfe. Stimmen sie überein, zeigen mir die Unterschiede zwischen den beiden abgegebenen Patches, was sich nach der Fehlermeldung geändert hat. In der JSON-Auswertung stehen die Prüfsummen unter `drafts` und die Ergebnisse des öffentlichen Beispiels unter `previews`.

Im Vergleichsbericht steht zum Beispiel **A → B → A → B**. Das bedeutet, dass der dritte Entwurf wieder mit dem ersten übereinstimmt und der vierte mit dem zweiten. Die Buchstaben beginnen bei jedem Versuch von vorn.

Sobald das Beispiel klappt, endet die Korrekturschleife. Das kann zu früh sein. Die [Teillösung](../../tasks/wiki-search/001-alias-fallback/solutions/partial.js) schafft „F1-Score“ und fällt bei „  f1-SCORE  “ durch. Im [Docker-Test](../../tests/test_docker.py) lasse ich deshalb nach einer kaputten ersten Fassung genau diese Teillösung abgeben. Der Agent soll aufhören, obwohl erst sieben der zwölf Verhaltensprüfungen bestehen. Die Ergebnisse der vollständigen Prüfung bekommt er erst gar nicht in den Chat.

## Selbst ausprobieren

[Python-Umgebung, Docker und Ollama einrichten](../../docs/setup.md#mit-einem-lokalen-modell)

```sh
agentlab compare --model qwen2.5-coder:3b --strategy direct --strategy inspect --strategy feedback --strategy iterate --strategy plan --repeat 1
agentlab compare --model qwen2.5-coder:3b --strategy inspect --strategy feedback --repeat 2
agentlab run --runtime docker --model qwen2.5-coder:3b --strategy plan --agent-seconds 600
```

Mit mehreren `--model`-Angaben läuft jede ausgewählte Strategie mit jedem Modell. Ohne Strategie bleibt `feedback` voreingestellt. Auf [GitHub](https://github.com/werzingerma/agent-eval-lab/actions/workflows/model.yml) wähle ich **Run workflow → strategies**. Jedes der drei Modelle bekommt einen eigenen Linux-Runner, auf dem alle fünf Varianten nacheinander laufen. Die drei Artefakte enthalten jeweils einen Vergleich und die zugehörigen Patches und Protokolle.

Jede Variante hat insgesamt 600 Sekunden für die Arbeit am Code. Das Zeitbudget startet bei einer Korrektur nicht neu. Die zusätzlichen Modellaufrufe kosten Tokens und Zeit. Für die Schlussprüfung gelten immer dieselben 30 Sekunden. In der Spalte **Testwerte** sehe ich, wie viele Abgaben überhaupt vollständige Zahlen für beide Testgruppen geliefert haben.

[Alle Versuche](../../README.md#versuche) · [Umgebung einrichten](../../docs/setup.md)
