# Muss ich für eine Zeile zwei Dateien neu schreiben?

Beim [Versuch mit verschiedenen Fehlermeldungen](../feedback/README.md) sollte ein Modell beim Schreiben eines Links ein Leerzeichen anders kodieren. Danach konnte die Suche die Tags nicht mehr richtig auslesen. Die Funktion zum Lesen war vorher in Ordnung. Ich hatte das Modell aber aufgefordert, auch diese Datei neu auszugeben.

Was wäre passiert, wenn ich nur die Funktion zum Schreiben ersetzt hätte?

## Erst einmal zum Aufwand

Im [Modelllauf](https://github.com/werzingerma/agent-eval-lab/actions/runs/51696961689) haben drei Modelle jeweils sechs kleine Fehler bekommen. Einen davon habe ich in den Seitenzähler eingebaut. Die restlichen fünf betreffen URL-Filter, die Formatierung von Links, die Schreibweise von Tags und das Nachladen von Treffern. Pro Aufgabe war genau eine Funktion in einer von zwei Dateien betroffen.

| Umfang | Ausgabetokens | Anderer Code übernommen | Komplett gelöst |
| --- | ---: | ---: | ---: |
| Beide Dateien | 4.074 | 7/18 | 1/18 |
| Nur die betroffene Datei | 2.289 | 7/18 | 1/18 |
| Nur die Funktion | 675 | 2/18 | 1/18 |
| Unified Diff mit strenger Prüfung | 4.093 | 1/18 | 1/18 |
| Beide Dateien mit automatischer Rücknahme | 4.074 | 7/18 | 1/18 |

Die zweite Datei war nach allen 18 Versuchen bytegenau dieselbe wie vorher. Allein durch das Weglassen dieser Ausgabe hätte ich 1.785 Tokens gespart, knapp 44 Prozent. Für mich ist das der klarste Befund aus dem Versuch.

Die kurze Funktionsausgabe sieht auf den ersten Blick noch besser aus. Allerdings kam 16-mal die ursprüngliche Funktion zurück, inklusive Fehler. Bei so wenigen erfolgreichen Reparaturen kann ich aus dem Tokenverbrauch allein keine Empfehlung für die Qualität der Änderungen ableiten.

## Eine richtige Rechnung an der falschen Stelle

Die einzige Aufgabe, die eines der Modelle vollständig lösen konnte, war der Seitenzähler. Bei 20 Treffern und zehn pro Seite liefert `Math.floor(total / size) + 1` eine Seite zu viel. Qwen2.5-Coder 1.5B gab beim Umschreiben der ganzen Datei und bei der einzelnen Funktion dieselbe falsche Rechnung zurück. Beim Diff gelang ihm diese Änderung.

```diff
-  return Math.floor(total / size) + 1
+  return Math.ceil(total / size)
```

Qwen2.5-Coder 3B löste die Aufgabe bei den anderen vier Varianten. Im Diff hatte das Modell ebenfalls eine passende Rechnung gefunden. Die neue Zeile stand aber als unveränderter Kontext im Patch. Git sucht dann im Ausgangscode nach einer Zeile, die dort noch gar nicht steht.

Das Labor akzeptiert einen Patch nur, wenn der gesamte Text zum unterstützten Format passt. Bei 16 der 18 Antworten stimmten Zeilen, Kontext oder die angegebenen Längen nicht. Eine weitere Antwort erreichte das Tokenlimit. Nur der Diff für den Seitenzähler ließ sich so übernehmen.

### Was Git tatsächlich übernimmt

Weil mein eigener Prüfer so viele Antworten ablehnte, habe ich die [gespeicherten Patches](diffs.json) zusätzlich mit `git apply --check` geprüft. Danach habe ich die von Git akzeptierten Patches in temporären Verzeichnissen angewendet und den entstandenen Code in Docker getestet.

Git nahm sieben der 17 vollständigen Antworten an. Bei drei blieb der Dateiinhalt gleich, bei drei gingen zuvor bestandene Fälle kaputt und eine reparierte den Seitenzähler. Ein Beispiel dafür ist der Patch für `lookup`. Git übernahm diese Änderung in der Nachbarfunktion.

```diff
-  return new URLSearchParams(query).getAll("tag")
+  return new URLSearchParams(query).get("tag") ?? null
```

Damit kam beim Lesen der Filter ein einzelner Wert zurück, obwohl der Aufrufer eine Liste erwartet. Alle vier Fälle für den Decoder scheiterten. Die eigentliche Funktion `lookup` stand im Text der Modellantwort weiter unten, außerhalb des angegebenen Änderungsblocks. Git ließ sie unverändert. Deshalb würde ich mir bei einem generierten Patch immer den tatsächlich übernommenen Diff ansehen.

## Was passiert mit dem kaputten Filter?

Im Hauptversuch gab es bei den vollständigen Dateien keine neuen Fehler. Die Rücknahme hatte dort also nichts zu tun. Für einen gezielten Gegencheck habe ich die [damaligen Antworten](filters.json) von Qwen2.5 3B noch einmal durch die ursprünglichen Filtertests geschickt. Der Ausgangscode bestand sieben von acht Fällen. Nur das Leerzeichen wurde anders kodiert als gefordert.

| Ursprüngliche Rückmeldung | Beide Dateien übernommen | Nur Encoder übernommen | Mit Rücknahme |
| --- | ---: | ---: | ---: |
| Kurze Fehlermeldung | 4/8 | 7/8 | 7/8 |
| Soll und Ist | 3/8 | 4/8 | 7/8 |
| Passende Anforderung | 4/8 | 7/8 | 7/8 |
| Drei Beispiele | 3/8 | 5/8 | 7/8 |
| Automatische Diagnose | 3/8 | 5/8 | 7/8 |

Die Beschränkung auf den Encoder schützt den Decoder. Sie verhindert aber nicht, dass der Encoder selbst schlechter wird. Bei der Variante mit drei Beispielen hat er danach etwa zweimal `tag=` vor den zweiten Wert geschrieben.

In allen fünf Fällen erkannte mindestens ein vorher bestandenes öffentliches Beispiel die Verschlechterung. Die Rücknahme stellte den alten Stand wieder her. Damit blieb das Problem mit dem Leerzeichen offen. Genau das möchte ich auch im Bericht sehen. Ein zurückgesetzter Versuch ist keine gelöste Aufgabe.

Die fünf Antworten stammen aus derselben Aufgabe und enthalten nur drei unterschiedliche Änderungsvorschläge. Ich habe den Fall ausgewählt, weil ich den Fehler schon kannte. Ob die Regel eine neue Regression erkennt, hängt davon ab, ob die öffentlichen Beispiele das betroffene Verhalten abdecken.

## Was ich im eigenen Projekt ändern würde

Bei einer gezielten Reparatur würde ich zuerst nur die betroffene Datei freigeben. Bei einem Umbau über mehrere Dateien würde ich vor dem ersten Entwurf festhalten, was bereits funktioniert. Hier war der entscheidende Test so einfach wie die Frage, ob aus einem gespeicherten Suchlink wieder dieselben Tags herauskommen.

Für den [Hauptversuch](https://github.com/werzingerma/agent-eval-lab/tree/cfddb2887f33070bfe034e6ca722a37a371656f8) gab es pro Modell und Aufgabe einen Durchgang mit Temperatur 0, Seed 42 und maximal 1.536 Ausgabetokens pro Antwort. Die Modelle kannten die Fehlerstelle. Bei `full`, `file` und `rollback` ist die erste Modellantwort identisch. Für die Funktionsdeklaration und den Patch gab es jeweils eine neue Anfrage mit denselben Ausgangsdateien. Die fünf Tabellenzeilen sind deshalb keine unabhängigen Modellläufe.

Die [Einzelwerte](comparison.md), die [Messdaten des Modelllaufs](comparison.json) und die [Ergebnisse der Wiederholung](replay.json) stehen hier im Ordner. Der [Docker-Test](https://github.com/werzingerma/agent-eval-lab/actions/runs/51697738931) hat außerdem die Punktzahlen aus dem Feedback-Versuch wiederhergestellt. Die [Anleitung](#selbst-ausprobieren) beschreibt, wie sich beide Versuche wiederholen lassen.

## Welche Änderungen ich übernehme

Für den Versuch habe ich sechs Funktionen aus der Suche auf [zwei Dateien](../../tasks/edits/src) verteilt. In jede Aufgabe baue ich genau einen [Fehler](../../tasks/edits/cases.json) ein. Zum Beispiel gewinnt beim Nachladen eines Titels plötzlich die letzte Zeile mit derselben ID. Das Modell bekommt beide Dateien, die betroffene Funktion, die Anforderung und einen fehlgeschlagenen Beispielaufruf. Die Fehlersuche nach der richtigen Datei ist hier schon erledigt.

| Variante | Was der Runner übernimmt |
| --- | --- |
| `full` | Erst die komplette betroffene Datei und dann die zweite Datei aus demselben Chat |
| `file` | Nur die erste Datei aus genau diesem Vorschlag |
| `function` | Eine einzeln angeforderte Funktionsdeklaration. Acorn prüft den Namen und bestimmt die Stelle zum Einsetzen. |
| `diff` | Einen separat angeforderten Unified Diff für die betroffene Datei. Der Runner prüft Pfade, Zeilennummern, Kontext und Zeilenzahlen im Speicher. |
| `rollback` | Den Vorschlag aus `full`, solange kein zuvor grünes öffentliches Beispiel fehlschlägt. Sonst bleiben beide Dateien im Ausgangszustand. |

Pro Funktion gibt es ein öffentliches Beispiel und drei weitere Fälle. Von den sechs öffentlichen Beispielen ist vor der Reparatur genau eines rot. Für die Rücknahme zählt jeder neu aufgetretene Fehler, auch wenn das Modell dafür den ursprünglichen behoben hat. Die 18 weiteren Fälle laufen erst nach dieser Entscheidung. Vollständig gelöst ist eine Aufgabe bei 24 bestandenen Fällen.

## Selbst ausprobieren

[Python-Umgebung, Docker und Ollama einrichten](../../docs/setup.md#mit-einem-lokalen-modell)

```sh
docker build -t agentlab-node:local .
agentlab edit-lab --model qwen2.5-coder:3b --task encodeTags
```

Ohne `--task` läuft das ganze Paket. Ein Laufordner enthält die Modellantworten, die tatsächlich geprüften Dateien und die Ergebnisse. Mit `agentlab edit-report` kann ich vollständige Laufordner oder mehrere ZIP-Archive zusammenfassen. Auf GitHub startet `workshop-edits` im [Workflow](https://github.com/werzingerma/agent-eval-lab/actions/workflows/model.yml) sechs Aufgaben für jedes der drei Modelle. So lese ich die heruntergeladenen Archive in PowerShell ein.

```powershell
$archives = (Get-ChildItem -File -Filter 'workshop-edits-*.zip').FullName
agentlab edit-report @archives
```

Mit `python scripts/replay_edits.py` kann ich die archivierten Diffs zusätzlich mit Git prüfen und die Filteraufgabe aus dem [Feedback-Versuch](../feedback/README.md) nachspielen. Git arbeitet dabei in einem temporären Verzeichnis. Die abgegebenen JavaScript-Module laufen in Docker. Für diese Wiederholung brauche ich kein Modell.

[Alle Versuche](../../README.md#versuche) · [Umgebung einrichten](../../docs/setup.md)
