# Was können die Modelle, wenn alle Dateien schon offen sind?

Bei der [Wiki-Aufgabe](../tools/README.md) musste das Modell erst herausfinden, wie meine Suche aufgebaut ist. Für diesen Versuch habe ich die Aufgaben so klein gemacht, dass der gesamte Ausgangscode in den ersten Prompt passt. Eine der Übungen besteht sogar nur aus einer Funktion mit einer einzigen Zeile.

## Der erste Durchgang

Pro Aufgabe und Modell gab es einen Entwurf ohne Rückmeldung. In der Tabelle zähle ich bestandene Fälle. Eine Aufgabe gilt erst als gelöst, wenn beide Testgruppen vollständig grün sind.

| Aufgabe | Qwen2.5-Coder 1.5B | Qwen2.5-Coder 3B | Qwen2.5 3B |
| --- | ---: | ---: | ---: |
| Seiten zählen | 3/7 | **7/7** | **7/7** |
| Markierungen zusammenführen | 4/8 | 3/8 | 4/8 |
| Tags ergänzen | 2/7 | 2/7 | 5/7 |
| Formatierung auslagern | 2/7 | 2/7 | 3/7 |
| Tests schreiben | 5/7 | keine Abgabe | 5/7 |
| Titel nachladen | 4/7 | 6/7 | 3/7 |
| Filter in Links speichern | 3/8 | 3/8 | 7/8 |

Der [erste Lauf](https://github.com/werzingerma/agent-eval-lab/actions/runs/51483585091) ist auf GitHub rot. Bei der Testaufgabe kam vom größeren Coder-Modell keine vollständige Antwort. Damals hatte ich für eine abgebrochene Antwort und ein erreichtes Tokenlimit dieselbe Fehlermeldung. Aus dem [ersten Protokoll](first-run.json) kann ich die Ursache im Nachhinein nicht mehr ablesen.

Die drei bestandenen Fälle beim Seitenzähler des kleinen Modells sagen übrigens wenig aus. Das Modell hat die Datei unverändert zurückgegeben. Genau diese drei Fälle konnte der Ausgangscode schon lösen.

## Was hat sich beim zweiten Durchgang geändert?

Ich habe den Runner so angepasst, dass er die Abschlussmeldung von Ollama auswertet. Anschließend habe ich [alle 21 Versuche wiederholt](https://github.com/werzingerma/agent-eval-lab/actions/runs/51484856323). Die Modellversionen, Prompts, Quelldateien, Tests und Budgets sind gleich geblieben. Die Einstellungen waren `direct`, Temperatur 0, Seed 42 und maximal 1.536 Ausgabetokens pro Antwort. Für die beiden Filterdateien gab es zwei Antworten im selben Chat.

Diesmal hat Ollama bei der Testaufgabe für Qwen2.5-Coder 3B nach genau 1.536 Tokens das Limit gemeldet. Damit ist der Versuch ungelöst. Ohne vollständige Datei gibt es keine Testwerte. Die einzige Änderung bei den gezählten Fällen gab es bei Qwen2.5 3B. Beim Nachladen der Titel blieben fehlende Treffer jetzt als `null` in der Liste. Damit stieg das Ergebnis von 3/7 auf 4/7.

Von den 20 Aufgaben-Modell-Paaren mit zwei vollständigen Abgaben hatten 14 beide Male exakt denselben Code. Beim kleinen Coder-Modell waren es sieben von sieben, beim größeren fünf von sechs und beim allgemeinen Modell zwei von sieben. Ein anderer Hash muss noch keine andere Lösung bedeuten. Bei den Filtern hat das allgemeine Modell beim zweiten Mal nur ein Semikolon ergänzt.

Für den Vergleich habe ich die Archive anhand ihrer Prüfsummen kontrolliert und die Entwürfe aus Ausgangsdateien und Patches rekonstruiert. Alle 40 vollständigen Entwürfe stimmen mit ihren protokollierten Prüfsummen überein. In den [Messwerten des zweiten Durchgangs](comparison.json) stehen pro Versuch die fehlgeschlagenen Fälle, die geänderten Dateien und die Tokenzahlen. Die Modelle liefen auf getrennten GitHub-Runnern. Die Zeiten verwende ich hier nur zur Fehlersuche.

In beiden Durchgängen konnten die zwei 3B-Modelle den Seitenzähler reparieren. Beim kleineren Modell blieb keine Aufgabe fehlerfrei. Für eine allgemeine Aussage über die Modellgrößen reichen sieben selbst geschriebene Aufgaben und zwei Durchgänge mit demselben Seed kaum aus. Die folgenden Beispiele zeigen, wo die Lösungen im ersten Durchgang konkret hängen geblieben sind.

## Ein Test, der zu viel verlangt

Die Aufgabe war, Tests für `take(ids, limit)` zu schreiben. Bei `take([1, 2, 3], 2)` sollen die ersten zwei IDs zurückkommen. Die ursprüngliche Liste muss danach immer noch drei Einträge haben. Für das Limit sind ganze Zahlen ab null erlaubt.

Im Entwurf von Qwen2.5-Coder 1.5B stand unter anderem dieser Testfall.

```js
{ ids: [1, 2, 3], limit: -1, expected: [] }
```

Das Problem mit dem zusätzlichen Grenzfall sieht man, wenn man zwei korrekte Lösungen nebeneinanderlegt.

```js
ids.slice(0, -1)                // [1, 2]
ids.filter((_, i) => i < -1)    // []
```

Für alle erlaubten Limits liefern beide Varianten dieselben Werte. Was bei −1 passieren soll, steht nirgends in der Aufgabe. Mit diesem einen Test lege ich also nebenbei eine neue Anforderung fest.

Dafür fehlt eine Prüfung, die ich wirklich brauche. `ids.splice(0, 2)` liefert ebenfalls `[1, 2]`. Danach enthält die ursprüngliche Liste nur noch `[3]`. Der Entwurf vergleicht bloß den Rückgabewert und lässt diesen Fehler durch.

Für meine eigenen Tests nehme ich daraus eine einfache Frage mit. Wenn ein Grenzfall fehlschlägt, an welcher Stelle habe ich eigentlich festgelegt, was dabei herauskommen soll?

## Ein Test, der immer rot ist

Qwen2.5 3B hat bei derselben Aufgabe Ergebnisse mit `take([1, 2, 3, 4], 2) === [1, 2]` verglichen. Das Array rechts ist ein neues Objekt. Selbst wenn die richtigen Zahlen zurückkommen, ist der Vergleich falsch.

Damit lehnt die Prüffunktion alle fünf fehlerhaften Varianten ab. Würde ich nur zählen, wie viele Fehler sie findet, käme ich auf 100 Prozent. Erst die beiden korrekten Varianten zeigen, dass der Test unbrauchbar ist.

## Sieben von acht bei den Filtern

Beim Speichern der Suchfilter hat Qwen2.5 3B beide Dateien geändert. Sogar „C++“ übersteht das Speichern und Wiederöffnen. Der einzige Unterschied steckt in einem Leerzeichen. Für `["a b", ""]` schreibt die Lösung mit `encodeURIComponent` den String `tag=a%20b&tag=`. Das geforderte Format von `URLSearchParams` ergibt `tag=a+b&tag=`.

Beide Links lassen sich wieder einlesen. Für die Aufgabe ist das genaue Format festgelegt, deshalb zählt der Fall als Fehler. Wenn mir in einer Anwendung nur die wiederhergestellten Filter wichtig wären, würde ich den Test anders schreiben.

## Schneller gesucht, falschen Titel gefunden

Beim Nachladen der Titel hat Qwen2.5-Coder 3B das wiederholte `find` durch eine `Map` ersetzt. Damit hält die Lösung das Zugriffslimit ein. Bei der Umstellung ändert sich aber auch, welche Zeile bei einer doppelten ID gewinnt.

```js
const rows = [{ id: 1, title: "A" }, { id: 1, title: "C" }]
rows.find(row => row.id === 1).title                 // "A"
new Map(rows.map(row => [row.id, row.title])).get(1) // "C"
```

`find` hört beim ersten Treffer auf. In der Map überschreibt der zweite Eintrag den ersten. Die [Referenzlösung](../../tasks/workshop/lookup/solutions/reference/src/lookup.js) prüft deshalb vor dem Einfügen, ob die ID bereits vorhanden ist.

## Aufgaben und Testfälle

| Aufgabe | Was ich prüfen will | Fälle |
| --- | --- | ---: |
| [Seiten zählen](../../tasks/workshop/page/prompt.md) | Bei 20 Treffern und 10 pro Seite brauche ich zwei Seiten. Was passiert bei null Treffern? | 7 |
| [Markierungen zusammenführen](../../tasks/workshop/merge/prompt.md) | Zwei Treffer können direkt aneinandergrenzen. Erst bei einer echten Überschneidung darf ich sie zusammenfassen. | 8 |
| [Tags ergänzen](../../tasks/workshop/tags/prompt.md) | „AI“ und „ai“ meinen dasselbe. Die erste Schreibweise soll im Filter stehen bleiben. | 7 |
| [Formatierung auslagern](../../tasks/workshop/format/prompt.md) | Verwenden Link und Anker nach dem Umbau wirklich dieselbe Funktion? | 7 |
| [Tests schreiben](../../tasks/workshop/tests/prompt.md) | Erkennen die Tests auch, wenn die richtige Liste zurückkommt und die Eingabe dabei verändert wird? | 7 |
| [Titel nachladen](../../tasks/workshop/lookup/prompt.md) | Wie oft muss ich durch die Tabelle gehen, wenn dieselbe ID dreimal auftaucht? | 7 |
| [Filter in Links speichern](../../tasks/workshop/filters/prompt.md) | Zwei Dateien müssen zusammenpassen. Aus „C++“ wird im Link „C%2B%2B“ und beim Öffnen wieder „C++“. | 8 |

Beim Refactoring könnte ich an beiden Stellen denselben Ausdruck stehen lassen. Die normalen Beispiele wären trotzdem grün. Deshalb ersetze ich in einer Kopie die neue Funktion durch eine, die immer denselben Testwert liefert. Taucht der Wert im Link und im Anker auf, verwenden beide den Helfer. Der Versuch setzt die in der Aufgabe verlangten Funktionsdeklarationen voraus.

Für die Testaufgabe bekommt die geschriebene Prüffunktion nacheinander sieben Varianten von `take`. Fünf haben jeweils einen Fehler. Zwei sind korrekt, einmal mit `slice` und einmal mit `filter`. Damit fällt auch ein Test auf, der grundsätzlich alles ablehnt. Bei der Performance-Aufgabe zähle ich mit einem Proxy die Lesezugriffe auf die Zeilen. Das prüft das vorgegebene Zugriffslimit für diese Eingaben. Wie viel Zeit eine große Tabelle spart, müsste ich separat messen.

## Selbst ausprobieren

Für die ersten drei Befehle reicht die [lokale Installation](../../docs/setup.md). Für den letzten lade ich vorab das [Modell mit Ollama](../../docs/setup.md#mit-einem-lokalen-modell).

```sh
agentlab list
agentlab show workshop-filters
agentlab run --suite workshop
docker build -t agentlab-node:local .
agentlab run --suite workshop --runtime docker --model qwen2.5-coder:3b --strategy direct
```

Ohne Modell erwarte ich 21 Kontrollläufe. Pro Aufgabe müssen die Ausgangsversion und die Teillösung an den vorher festgelegten Fällen scheitern. Die Referenz muss alle Fälle bestehen. Im Bericht stehen die einzelnen Fehler und der Patch. Für die Übungen liegen alle Ausgangsdateien mit Prüfsummen im [Katalog](../../tasks/workshop). Die Option `--repo` gehört zur ursprünglichen Wiki-Aufgabe.

Auf GitHub startet **Run workflow → workshop** im [Ollama-Experiment](../../.github/workflows/model.yml) drei getrennte Läufe. Jedes Modell hat pro Aufgabe 300 Sekunden und einen Entwurf. Bei den Filtern frage ich beide Dateien nacheinander im selben Chat ab. Zum Schluss prüft der Runner beide zusammen. Die Zeiten verschiedener Runner sind nur bedingt vergleichbar.

Bei diesen Übungen sind alle Quelldateien schon im ersten Prompt. Deshalb haben `inspect` und `direct` hier dieselben Informationen. Die Strategien mit Feedback sehen vor der Abgabe nur das erste Beispiel aus der Aufgabenstellung. Bei `tools` prüfe ich zusätzlich Syntax und Exportnamen. Die Schwierigkeitsgrade im Katalog sind meine Einschätzung.

Bei den Modellversuchen unterscheide ich zwei Fälle. Meldet Ollama am Ende der Antwort ausdrücklich `done_reason: length`, hat das Modell sein Budget aufgebraucht. Der Versuch zählt als ungelöst und bekommt keine Testwerte. Der Runner verwirft den unvollständigen Code. Bricht die Übertragung ab oder fehlt die Abschlussmeldung, bleibt das ein Lauffehler.

[Alle Versuche](../../README.md#versuche) · [Umgebung einrichten](../../docs/setup.md)
