# Was hat das Modell nach der Rückmeldung geändert?

Für den Vergleich nehme ich die [sieben Übungen zur Suche](../workshop/README.md). Diesmal interessiert mich vor allem der Unterschied zwischen dem ersten Entwurf und der Fassung, die das Modell am Ende abgibt. Denn wenn der erste Entwurf schon stimmt, kann ich den Erfolg schlecht der anschließenden Testausgabe zuschreiben.

## Kann das kleine Modell mit den größeren mithalten?

Beim Seitenzähler ja. Mit einer Rückmeldung löst Qwen2.5-Coder 1.5B genau dieselbe eine Aufgabe wie die beiden 3B-Modelle bei der direkten Abgabe. Mehr als diese eine Aufgabe löst das kleine Modell mit keiner der fünf Strategien. Das größere Coder-Modell schafft mit einem Plan oder mit Werkzeugen zusätzlich das Refactoring.

| Strategie | Gelöst | Korrekturen | Eingabetokens | Ausgabetokens |
| --- | ---: | ---: | ---: | ---: |
| Direkte Abgabe | 2/21 | 0 | 6.362 | 2.771 |
| Eine Korrektur | 3/21 | 13 | 12.412 | 3.983 |
| Bis zu drei Korrekturen | 3/21 | 37 | 30.132 | 5.574 |
| Plan und bis zu drei Korrekturen | 4/21 | 41 | 49.098 | 6.694 |
| Werkzeuge und bis zu drei Korrekturen | 3/21 | 32 | 19.708 | 4.607 |

Die 21 Versuche in einer Zeile sind sieben Aufgaben mal drei Modelle. Ich zähle jeden weiteren vollständigen Entwurf als Korrektur, auch wenn am Ende derselbe Code darin steht. Die Tokenzahlen enthalten alle Modellaufrufe der jeweiligen Zeile, einschließlich Planung und unvollständiger Antworten.

Mit drei erlaubten Korrekturen statt einer bekam ich 24 zusätzliche Entwürfe. Am Ende waren genau dieselben drei Versuche erfolgreich. Für diese Aufgaben würde ich deshalb erst einmal mit einer Korrektur anfangen und prüfen, ob der Hinweis überhaupt zum Fehler passt.

### Was zwischen erstem und letztem Entwurf passiert ist

Bei 54 Versuchen gab es mindestens eine Korrektur. In 27 davon blieben alle Entwürfe bytegenau gleich. Bei vier Versuchen wurde aus einem unvollständigen Ergebnis eine gelöste Aufgabe. Dreimal ging es um den Seitenzähler, einmal um das Refactoring. Keine vorher vollständig gelöste Aufgabe ging verloren. Einzelne Ergebnisse wurden aber schlechter. Beim Nachladen der Titel fiel das kleine Coder-Modell mit `iterate` von vier auf zwei bestandene Fälle.

In 30 Versuchen meldete der Runner während der Bearbeitung ein grünes Beispiel. Bei 18 davon scheiterte die Abgabe trotzdem an weiteren Fällen. In dieser Zahl fehlen die direkten Abgaben und alle Entwürfe, für die das Modell nach der letzten erlaubten Korrektur keine Vorschau mehr bekam.

## Dreimal derselbe Fehler beim Seitenzähler

Die Suche zeigt zehn Treffer pro Seite. Bei genau 20 Treffern soll es zwei Seiten geben. Die Ausgangsversion rechnet so.

```js
Math.floor(total / size) + 1
```

Das passt für 21 Treffer. Bei 20 ist die letzte Seite aber schon voll und ich bekomme eine leere dritte Seite dazu.

Qwen2.5-Coder 1.5B hat bei `feedback`, `iterate` und `tools` zuerst genau diesen Code zurückgegeben. Alle drei Varianten bekamen beim öffentlichen Beispiel den Hinweis `Expected 2, got 3`. Danach gingen die Lösungen auseinander.

| Variante | Was danach passiert ist | Bestandene Fälle |
| --- | --- | ---: |
| `feedback` | Das Modell ersetzt die Rechnung durch `Math.ceil(total / size)`. | 3 → 7 |
| `iterate` | Dieselbe Änderung reicht schon beim ersten Anlauf. Das Beispiel ist grün und die Schleife endet. | 3 → 7 |
| `tools` | Die statische Prüfung findet keinen Fehler. Das Modell wiederholt den Entwurf, bekommt einen frischen Chat und gibt ein drittes Mal denselben Code ab. | 3 → 3 |

Bei `tools` steht die Diagnose zusammen mit den gefundenen Exportnamen im Chat. Bei `feedback` ist die Aufforderung kürzer. Ob dieser Unterschied die Ursache war, kann ich aus einem Versuch nicht ableiten.

Bei `plan` war der Code schon vor der ersten Rückmeldung richtig. Im Plan stand noch, zum Quotienten eine Eins zu addieren. Im Code verwendet das Modell dann aber `Math.ceil`. Wenn ich nur den Plan gelesen hätte, hätte ich die Lösung falsch eingeschätzt.

## Ein grünes Beispiel und zwei verschwundene Funktionen

Bei der [Refactoring-Aufgabe](../../tasks/workshop/format/prompt.md) sollen `anchor` und `path` die Formatierung an eine gemeinsame Funktion abgeben. Der erste Entwurf von Qwen2.5-Coder 3B bei `direct` und `tools` bestand nur noch aus dieser Funktion.

```js
export function slug(text) {
  return text.trim().toLowerCase().replaceAll(" ", "-")
}
```

Das öffentliche Beispiel `slug(" A B ")` liefert wie gewünscht `"a-b"`. Bei `feedback` und `iterate` kam derselbe Entwurf und damit endete die Bearbeitung sofort. Wer bisher `anchor` oder `path` importiert, bekommt jetzt schon beim Laden des Moduls einen Fehler.

Bei `tools` prüft der Runner vor dem Beispiel die Exportnamen. Er meldete beide fehlenden Funktionen. Im nächsten Entwurf waren sie wieder da und riefen beide `slug` auf. Damit stieg das Ergebnis von zwei auf sieben bestandene Fälle. Mit `plan` kam das Modell ebenfalls auf sieben. Diesmal stand die Umstellung der beiden Aufrufer schon im Plan und der erste Entwurf war vollständig.

## Vier Versuche, eine einzige Datei

Für die [Testaufgabe](../../tasks/workshop/tests/prompt.md) sollte `verify(take)` bei einem Fehler `false` zurückgeben. Mit `plan` schrieb das größere Coder-Modell mehrere Testfälle und verglich die Arrays mit `assert.deepEqual`. Der erste Test erkannte korrekt, dass die übergebene Funktion das Limit ignoriert. Allerdings löste der Vergleich eine Exception aus. Die erwartete Rückgabe blieb aus.

Die Testausgabe zeigte die zwei überzähligen Listeneinträge. Sie sagte dem Modell aber nicht, dass die Exception das Problem war. Alle vier Entwürfe hatten dieselbe Prüfsumme. Beim nächsten Versuch würde ich gezielt testen, ob ein Hinweis auf den erwarteten Rückgabetyp hier mehr bringt als ein weiterer identischer Fehlerbericht.

## Wie ich gemessen habe

Im [GitHub-Lauf](https://github.com/werzingerma/agent-eval-lab/actions/runs/51486624189) mit [diesem Stand des Runners](https://github.com/werzingerma/agent-eval-lab/tree/3c93bf8abaed8a0f95b2b4d085ed64bac95a0fe3) hatte jede Kombination einen eigenen Linux-Runner. Das Modell lief dort lokal in Ollama, die Codeprüfung in separaten Docker-Containern. Wie im ersten Durchlauf waren Temperatur 0, Seed 42 und maximal 1.536 Ausgabetokens pro Antwort eingestellt. Für die zusätzlichen Schritte habe ich das Zeitbudget pro Aufgabe für alle Varianten von 300 auf 600 Sekunden angehoben. Die direkte Variante lief deshalb ebenfalls neu.

Jede Kombination aus Modell, Strategie und Aufgabe kam einmal dran. Vor der Abgabe dürfen die Modelle nur das erste Beispiel aus der Aufgabenstellung ausprobieren. Bei `tools` kommen statische Prüfungen hinzu. Erst nach der letzten Modellantwort prüfe ich alle Fälle. Für die 101 vollständigen Abgaben habe ich die Dateien aus den Patches rekonstruiert und die Prüfsummen mit den Protokollen verglichen. Alle stimmten überein.

Viermal erreichte Qwen2.5-Coder 3B bei der Testaufgabe das Tokenlimit. Das zählt als ungelöst. Bei vier weiteren Abgaben brach die Ausführung des Lösungscodes ab. Die Infrastruktur meldete keinen Lauffehler.

Mit nur einem Durchgang pro Kombination kann schon ein anderer erster Entwurf das Ergebnis verschieben. Und bei fünf der sieben Aufgaben gab es gar keine vollständige Lösung. Daraus würde ich keine allgemeine Rangliste für Coding-Modelle ableiten.

Die [Einzeltabellen](comparison.md) zeigen die Veränderungen pro Aufgabe. In den [Messwerten](comparison.json) stehen auch die fehlerhaften Fälle, Prüfsummen, Beispielergebnisse, Neustarts und Tokenzahlen. Die [Anleitung unten](#selbst-ausprobieren) beschreibt, wie ich den Vergleich wiederhole.

## Wie ich den Effekt der Korrektur prüfe

Wenn ein Modell mit drei Versuchen mehr Aufgaben löst als mit einem, würde ich erst mal sagen, dass die Korrektur geholfen hat. Bei den [ersten sieben Übungen](../workshop/README.md) kamen aber schon beim Wiederholen desselben Prompts unterschiedliche Lösungen heraus. Vielleicht war der erste Entwurf beim zweiten Durchgang einfach besser.

Deshalb merke ich mir jetzt den ersten vollständigen Entwurf pro Versuch. Erst wenn der Chat vorbei ist, lasse ich die ganze Testsuite auf die Abgabe und auf den ersten Entwurf los. Bei identischem Code reicht eine Auswertung. So kann ich zum Beispiel sehen, ob eine Korrektur zwar den öffentlichen Beispielfall repariert, aber einen anderen Test kaputt macht. Die zusätzliche Prüfung zählt nicht zur gemessenen Laufzeit.

| Strategie | Vor dem ersten Entwurf | Danach |
| --- | --- | --- |
| `direct` | Aufgabe und alle Ausgangsdateien | Sofort abgeben |
| `feedback` | Wie bei `direct` | Bei einem Fehler im öffentlichen Beispiel einmal korrigieren |
| `iterate` | Wie bei `direct` | Bis zu drei Korrekturen am selben Beispiel |
| `plan` | Erst ein bis drei Schritte aufschreiben | Wie bei `iterate` |
| `tools` | Wie bei `direct` | Syntax und Exportnamen prüfen, dann das Beispiel ausführen. Bis zu drei Korrekturen, bei wiederholten Fehlern kann der Chat neu starten |

Wenn das Beispiel passt, endet die Korrektur. Ein grünes Beispiel sagt also noch nichts darüber aus, ob der Rest funktioniert. Die Werkzeuge dürfen bei einem kaputten letzten Entwurf auf eine frühere, statisch gültige Fassung zurückgreifen. Die Dateiauswahl aus `inspect` entfällt, weil bei diesen Aufgaben alle Dateien schon offen sind.

## Selbst ausprobieren

[Python-Umgebung, Docker und Ollama einrichten](../../docs/setup.md#mit-einem-lokalen-modell)

Im [Workflow](https://github.com/werzingerma/agent-eval-lab/actions/workflows/model.yml) startet `workshop-strategies` alle 15 Kombinationen aus drei Modellen und fünf Strategien. Jeder Job bearbeitet alle sieben Aufgaben. Lokal kann ich mit einem Modell anfangen.

```sh
agentlab compare --suite workshop --model qwen2.5-coder:1.5b --strategy direct --strategy feedback --strategy iterate --strategy plan --strategy tools --repeat 1 --agent-seconds 600
```

An `agentlab workshop-report` übergebe ich den erzeugten Vergleichsordner, mehrere einzelne Laufordner oder die heruntergeladenen ZIP-Archive. Der Befehl erzeugt einen neuen Ordner mit einer Tabelle und allen Einzelwerten. Für den Vergleich mit einer einzigen Korrekturrunde reichen diese zwei Archive aus demselben Lauf.

```sh
agentlab workshop-report workshop-strategies-coder-small-direct.zip workshop-strategies-coder-small-feedback.zip
```

Für den Bericht brauche ich pro Modell einmal `direct` und dieselben weiteren Strategien. Jede Aufgabe muss genau einmal vorkommen. Bei unterschiedlichen Modellständen unter demselben Namen, anderen Aufgaben, veränderten Tests oder abweichenden Budgets bricht die Auswertung ab.

[Alle Versuche](../../README.md#versuche) · [Umgebung einrichten](../../docs/setup.md)
