# Drei Modelle und ein Fehler in der Wiki-Suche

Die Aufgabe war, bei einer leeren Suche nach „F1-Score“ einen zweiten Versuch mit „F1“ zu machen. Mich hat vor allem interessiert, ob ein Modell auch die anderen Schreibweisen im Wörterbuch berücksichtigt. So weit kam ich bei diesem Durchlauf gar nicht. **Keine der sechs Abgaben hat die komplette Testsuite durchlaufen.**

| Modell | Gelöst | Runde 1 | Runde 2 | Eingabetokens | Ausgabetokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen2.5-Coder 1.5B | 0/2 | 20,8 s | 13,9 s | 2.087 | 256 |
| Qwen2.5-Coder 3B | 0/2 | 32,5 s | 31,5 s | 2.290 | 327 |
| Qwen2.5 3B | 0/2 | 56,7 s | 56,0 s | 5.436 | 367 |

Die Tokenzahlen gelten jeweils für einen Versuch. Sie waren in beiden Runden pro Modell identisch. Alle Modelle haben nach dem öffentlichen Beispiel „F1-Score“ einmal nachgebessert. Beim Vergleich der abgegebenen Patches waren die beiden Fassungen **pro Modell** bytegenau gleich. Die beiden Runden sind also vor allem ein Hinweis darauf, wie gut sich der Lauf wiederholen lässt.

## Was jeweils schiefging

### Qwen2.5-Coder 1.5B · Woher kommt das Profil?

Das Modell hat genau eine Datei geöffnet, [search.js](../../tasks/wiki-search/001-alias-fallback/fixture/src/search.js). Dort steht ziemlich weit oben `export const profiles`. Im abgegebenen Patch steht dann diese Zeile.

```js
import { profiles } from '../profiles'
```

Diesen Pfad gibt es im Snapshot gar nicht. Node bricht schon beim Laden des Moduls mit `ERR_MODULE_NOT_FOUND` ab. Das Modell hat die richtige Datei gelesen und sich für den Import trotzdem einen neuen Pfad ausgedacht.

### Qwen2.5-Coder 3B · Ein Feld zu viel

Die größere Coder-Variante hat [das Wörterbuch](../../tasks/wiki-search/001-alias-fallback/fixture/data/expansion.json) angefordert. Der JSON-Import klappt. Beim ersten Aufruf sucht die Funktion mit `data.expansion.find(...)` nach dem passenden Eintrag. Der Inhalt der Datei ist direkt ein Array. Das Feld `expansion` fehlt, deshalb läuft der Zugriff auf `find` in einen `TypeError`.

Ein zweiter Fehler fällt beim Lesen auf. Bei einer erfolgreichen Suche würde die Funktion die ursprünglichen `ids` zurückgeben. Die sind genau in dem Fall leer, den die Aufgabe beheben soll.

### Qwen2.5 3B · Drei Dateien gelesen, schon beim Einlesen gescheitert

Die allgemeine Variante hat die Wortsuche, die Profile und das Wörterbuch gelesen. In der Abgabe steht dieser Import.

```js
import { data } from '../data/expansion.json' { type: 'json' }
```

Vor der zweiten Klammer fehlt `with`. Node meldet `SyntaxError: Unexpected token '{'`. Dabei war sogar ein Beispiel für den JSON-Import Teil der [Anweisung an alle drei Modelle](../../src/agentlab/coding.py).

## Was ich daraus mitnehme

Ein leeres Ergebnisfeld für die 298 Suchlisten ist etwas anderes als 0 richtige Listen. Im ersten Fall fehlt mir die Messung. Ich weiß hier nur, dass die abgegebene Funktion die Aufgabe nicht löst. Aus den Laufzeiten kann ich deshalb auch keinen Sieger ableiten.

Die Fehlermeldung bekommt das Modell beim öffentlichen Beispiel schon heute. Mich würde interessieren, ob es einen falschen Import eher korrigiert, wenn es dazu noch einmal die Liste der verfügbaren Dateien sieht. Dafür würde ich nur die Rückmeldung verändern und die drei Modelle mit denselben Dateien starten.

## Versuchsaufbau

Im [GitHub-Lauf](https://github.com/werzingerma/agent-eval-lab/actions/runs/51344597823) lief jede Runde in der Reihenfolge der Tabelle auf demselben Linux-Runner. Die Modell-Downloads waren vor der Zeitmessung fertig. Das Laden des Modells, die Dateiauswahl, der Entwurf, das Beispiel, die Korrektur und die abschließende Prüfung sind in der Zeit enthalten. Es gab keine technischen Lauffehler.

- [Aufgabe](../../tasks/wiki-search/001-alias-fallback/prompt.md) und [Stand des Runners](https://github.com/werzingerma/agent-eval-lab/tree/8625b8b8f0cd79987da60ea014c16f800711e267)
- [Messdaten mit Modell-Digests, Parametern, Dateiauswahl und Fehlern](comparison.json)
- [Den Vergleich selbst starten](#selbst-ausprobieren)

Die Dateinamen für Patches und Protokolle in den Messdaten beziehen sich auf das zeitlich begrenzt verfügbare Workflow-Artefakt `experiment`.

## Selbst ausprobieren

[Python-Umgebung, Docker und Ollama einrichten](../../docs/setup.md#mit-einem-lokalen-modell)

Für den [Workflow auf GitHub](https://github.com/werzingerma/agent-eval-lab/actions/workflows/model.yml) wähle ich unter **Run workflow** den Modus **benchmark**. Der Modus **single** startet den [Einzelversuch](../wiki-search/README.md).

```sh
ollama pull qwen2.5-coder:1.5b
ollama pull qwen2.5-coder:3b
ollama pull qwen2.5:3b
agentlab compare --model qwen2.5-coder:1.5b --model qwen2.5-coder:3b --model qwen2.5:3b --repeat 2 --agent-seconds 600
```

Ich kann die Modelle über `--model` austauschen. Für einen reinen Modellvergleich müssen mindestens zwei unterschiedliche Modelle in Ollama installiert sein. Wenn ich dieselbe Version unter zwei Namen angebe, fällt das vor dem Start über den Digest auf.

Pro Runde ist jedes Modell einmal dran. Der Runner liest die Aufgabenstellung, den Snapshot und die Testfälle vorab ein. Jedes Modell startet mit einem neuen Chat und hat dieselbe Gelegenheit, das öffentliche Beispiel einmal nachzubessern. Die Ausführung des Codes erfolgt immer in Docker.

### Wie ich den Vergleich lese

In `runs/<Lauf>/comparison.md` stehen die Ergebnisse nebeneinander. Über den Einzelbericht komme ich zur jeweiligen Änderung. In `comparison.json` finde ich auch die Reihenfolge, die Modellversionen, die Prüfsummen und die Werte jedes Versuchs. Auf GitHub bekomme ich die Dateien für 14 Tage als Artefakt **experiment**.

- **Gelöst** zählt die vollständig gelösten Aufgaben unter den auswertbaren Versuchen. Ein Absturz im Lösungscode zählt als ungelöst. Ein Ausfall des Modellservers steht separat unter **Lauffehler**. Deshalb prüfe ich zuerst, wie viele Versuche überhaupt ausgewertet werden konnten.
- **Dauer** läuft von der ersten Modellanfrage bis zur abgeschlossenen Bewertung, einschließlich eines möglichen Ladens des Modells. Die Downloads sind vorher fertig. Auf GitHub laufen alle Versuche nacheinander auf derselben Maschine.
- **Eingabe und Ausgabe** sind die von Ollama gemeldeten Tokenzahlen, je Versuch über alle Antworten summiert. Ein zweiter Entwurf kostet also auch noch einmal Eingabetokens. Für Zeit und Tokens zeigt die Übersicht den Median. Bei zwei Werten ist das genau die Mitte.
- **Korrekturen** gibt an, wie oft das Modell einen zweiten Entwurf abgegeben hat. Ob die Änderung geholfen hat, sehe ich erst am Ergebnis. Die vollständigen Tests laufen ausschließlich nach der letzten Abgabe.

Temperatur 0 und Seed 42 bleiben für beide Runden gleich. So kann ich prüfen, ob dieselbe Aufgabe beim nächsten Durchgang wieder am selben Fehler scheitert. Für Aussagen über andere Projekte fehlen mir hier noch weitere Aufgaben.

[Alle Versuche](../../README.md#versuche) · [Umgebung einrichten](../../docs/setup.md)
