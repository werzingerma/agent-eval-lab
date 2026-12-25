<h1 align="center">Agent Evaluation Lab</h1>

<p align="center">
  <a href="docs/setup.md">Selbst ausprobieren</a> ·
  <a href="#versuche">Versuchsberichte</a> ·
  <a href="docs/architecture.md">Aufbau</a> ·
  <a href="https://github.com/werzingerma/agent-eval-lab/actions/workflows/check.yml"><img alt="Lab checks" src="https://github.com/werzingerma/agent-eval-lab/actions/workflows/check.yml/badge.svg" align="middle"></a>
</p>

**Was muss ich einem Coding-Agenten nach einem fehlgeschlagenen Test zeigen, damit er den Fehler behebt?** Dafür habe ich kleine Aufgaben aus meiner [Wiki-Suche](https://github.com/werzingerma/wiki-search) genommen und drei lokale Sprachmodelle daran arbeiten lassen. Hier sammle ich die Aufgaben, den Code zum Ausprobieren und meine Notizen zu den Ergebnissen.

## Die neue Funktion läuft. Wo sind die beiden alten?

In [dieser Datei](tasks/workshop/format/fixture/src/format.js) habe ich zweimal denselben Ausdruck stehen. `anchor` macht aus einem Titel einen Sprung zu einer Überschrift, `path` einen Link ins Wiki. Ich wollte die gemeinsame Formatierung in eine Funktion namens `slug` auslagern.

Der erste Vorschlag von Qwen2.5-Coder 3B passte genau zum Beispiel aus der Aufgabe. Bei `slug(" A B ")` kam `"a-b"` heraus. **Das war allerdings schon die ganze Datei.** Wer jetzt `anchor` oder `path` aufrief, bekam einen Fehler.

Ich habe den Chat an dieser Stelle fünfmal kopiert. In jeder Kopie bekam das Modell einen anderen Hinweis und genau einen Versuch, die Datei zu reparieren.

[![Von sieben Tests bestanden zunächst zwei. Nach der Korrektur waren es mit einfacher Fehlermeldung einer, mit Soll und Ist drei, mit zusätzlicher Regel drei, mit allen Beispielen sieben und mit einer Diagnose ebenfalls sieben.](docs/assets/feedback.svg)](experiments/feedback/README.md#ein-refactoring-fünf-antworten)

Nach dem Hinweis auf Soll- und Istwert musste ich zweimal hinsehen. Beide alten Funktionen waren wieder da und verwendeten sogar `slug`. Dafür fehlte jetzt das `export` vor `slug`.

Bei [sieben Aufgaben und drei Modellen](experiments/feedback/comparison.md) fällt der Unterschied viel kleiner aus. Mit der kurzen Fehlermeldung waren 3 von 21 Aufgaben gelöst, mit der Diagnose 4 von 21. **Genau dieses eine Refactoring machte den Unterschied.**

## Versuche

Angefangen hat das Ganze mit einem Fehler in meiner Suche. Bei „F1“ fand ich den Artikel zur Klassifikation, bei „F1-Score“ blieb die Liste leer. Mit einer einzelnen `if`-Abfrage konnte ich den Test für „F1-Score“ grün bekommen. Bei „kNN“ hatte ich dann immer noch dasselbe Problem.

| Frage | Was mir beim Ausprobieren aufgefallen ist |
| --- | --- |
| [Woran erkenne ich, ob die Suche repariert ist?](experiments/wiki-search/README.md) | Selbst ohne Änderung stimmen schon 291 von 298 Trefferlisten. |
| [Wo scheitern die drei Modelle?](experiments/models/README.md) | Ein Modell liest das richtige Wörterbuch und greift dann auf ein Feld zu, das es gar nicht gibt. |
| [Wann lohnt sich ein weiterer Anlauf?](experiments/retries/README.md) | In 13 von 21 Korrekturen kam eine frühere Fassung zurück. |
| [Hilft ein Hinweis auf den richtigen Import?](experiments/tools/README.md) | Der Parser erkennt 12 von 13 Abbrüchen vorab. Im neuen Durchlauf löst trotzdem kein Modell die Aufgabe. |
| [Was passiert bei kleineren Aufgaben?](experiments/workshop/README.md) | Ein vom Modell geschriebener Test erkennt alle fünf fehlerhaften Lösungen. Er lehnt auch die beiden richtigen ab. |
| [Was ändert sich zwischen erstem und letztem Entwurf?](experiments/strategies/README.md) | Bei 27 von 54 Versuchen mit Korrekturen blieb der Code jedes Mal identisch. |
| [Welche Fehlermeldung hilft?](experiments/feedback/README.md) | Zwei Varianten lösen gleich viele Aufgaben. Bei einer gehen deutlich mehr vorher bestandene Fälle verloren. |
| [Wie viel Code soll das Modell neu schreiben?](experiments/edit-scope/README.md) | Die zweite Datei kam 18-mal unverändert zurück. Dafür gingen 1.785 Ausgabetokens drauf. |

## Selbst ausprobieren

Für den Einstieg reichen Python ab 3.12 und Node.js ab 22.15 mit npm. Nach der [Installation für Windows, Linux oder macOS](docs/setup.md) kann ich die drei bekannten Lösungen ohne Modell vergleichen.

```sh
agentlab show wiki-search-001
agentlab run --suite wiki-search
```

Bei der Teillösung steht unter **Gelöst** ein Nein und unter **Erwartet** ein Ja. Genau das will ich sehen. Der Test hat den eingebauten Sonderfall erkannt. Den Bericht und den Patch finde ich anschließend unter `runs/`.

Für das Refactoring von oben brauche ich zusätzlich [Docker und Ollama](docs/setup.md#mit-einem-lokalen-modell).

```sh
agentlab feedback-lab --model qwen2.5-coder:3b --tasks format
```

## Wie der Code geprüft wird

![Der Python-Runner spricht mit dem lokalen Modell und gibt den Entwurf an Node.js in Docker. Die Ergebnisse vergleicht er mit den Sollwerten und speichert Bericht, Patch und Protokoll.](docs/assets/runner.svg)

Während der Arbeit sieht das Modell nur die Rückmeldung zu ausgewählten Beispielen. Die übrigen Fälle prüfe ich nach der Abgabe. Den Ablauf beschreibe ich im [Versuchsaufbau](docs/architecture.md).

Die [Aufgaben](tasks/) enthalten jeweils den Ausgangscode, die Aufgabenstellung und die Testfälle. Der [Runner](src/agentlab/) führt die Versuche aus. Die [Tests des Runners](tests/) prüfen unter anderem, ob ein kaputter Entwurf den nächsten Versuch beeinflussen kann.

Die Aufgaben hängen eng mit meinem Wiki zusammen. Aus diesen Läufen würde ich keine Rangliste der Modelle ableiten. Für mein nächstes Refactoring würde ich zuerst einen Test mit den alten Aufrufen schreiben. Dass die neue Hilfsfunktion allein funktioniert, hat mir hier ziemlich wenig gesagt.
