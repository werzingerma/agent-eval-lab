# Wieso findet meine Suche „F1“, aber keinen „F1-Score“?

Der Fehler stammt aus einer älteren Version meiner [Wiki-Suche](https://werzingerma.github.io/#suchprojekt). Suche ich nach „F1“, finde ich den Artikel zur Klassifikation. Gebe ich „F1-Score“ ein, bleibt die Liste leer. Mit einer einzelnen `if`-Abfrage kann ich genau dieses Beispiel reparieren. Bei „kNN“ habe ich dann aber immer noch dasselbe Problem.

Im [Wörterbuch](../../tasks/wiki-search/001-alias-fallback/fixture/data/expansion.json) steht die Zuordnung schon. Ich muss sie nur dann nachschlagen, wenn die erste Suche leer bleibt. Sonst kann es passieren, dass ich einen passenden Treffer durch einen schlechteren ersetze.

## Woran erkenne ich eine brauchbare Lösung?

Ich lasse dieselbe Aufgabe mit drei kleinen Skriptlösungen laufen. Dadurch weiß ich schon vorher, welche Tests fehlschlagen müssen. Ein Sprachmodell brauche ich für diesen Schritt noch nicht.

| Kontrolle | Änderung | Gezielte Fälle | Identische Trefferlisten |
| --- | --- | ---: | ---: |
| `noop` | Lässt die ursprüngliche Liste stehen | 6/12 | 291/298 |
| [`partial`](../../tasks/wiki-search/001-alias-fallback/solutions/partial.js) | Behandelt nur den exakten Text „F1-Score“ | 7/12 | 292/298 |
| [`reference`](../../tasks/wiki-search/001-alias-fallback/solutions/reference.js) | Verwendet das Wörterbuch bei einer leeren Liste | 12/12 | 298/298 |

Schon ohne eine Zeile zu ändern, stimmen über 97 Prozent der Listen mit der Referenz überein. Das liegt daran, dass die meisten Anfragen gar keine alternative Schreibweise brauchen. Eine einzelne Erfolgsquote hätte mir hier wenig geholfen.

**Gelöst** bedeutet, dass alle Prüfungen bestanden sind. **Erwartet** bedeutet, dass genau die im [Aufgabenformat](../../tasks/wiki-search/001-alias-fallback/task.yaml) eingetragenen Fälle fehlschlagen. Bei `partial` erwarte ich deshalb „Nein“ und „Ja“. Selbst wenn die Anzahl der Fehler gleich bleibt, fällt ein Tausch der betroffenen Fälle auf.

Die 298 Listen prüfen, ob sich das Verhalten gegenüber der freigegebenen Suche geändert hat. Auch ein bekannter Fehlalarm kann dabei genau der Referenz entsprechen. Die Relevanz der Antworten habe ich im [Suchprojekt](https://github.com/werzingerma/wiki-search/blob/main/results/final.md) separat ausgewertet.

## Der erste Versuch mit einem Modell

Bei `partial` habe ich die Abkürzung selbst eingebaut. Mich interessiert, ob ein Modell von allein auf dieselbe Idee kommt. Dafür bekommt es den Fehlerbericht zu „F1-Score“ und die leere Funktion. Was „kNN“ mit dem Problem zu tun hat, kann es beim Lesen des Wörterbuchs herausfinden.

### Der erste abgegebene Patch

Im [Lauf mit Qwen2.5-Coder 3B](https://github.com/werzingerma/agent-eval-lab/actions/runs/51343090025) hat das Modell genau eine Datei angefordert, das Wörterbuch. Nach knapp 40 Sekunden fiel der erste Entwurf beim Beispiel durch. Nach insgesamt 60,9 Sekunden lag das Ergebnis der zweiten Fassung vor.

Die Stelle, an der die Suche abbricht, sieht auf den ersten Blick plausibel aus.

```js
const expandedQuery = data.expansion.find(row => row.includes(query.toLowerCase()))
```

In [expansion.json](../../tasks/wiki-search/001-alias-fallback/fixture/data/expansion.json) steht ganz außen aber schon ein Array. Der Import heißt `data`, also wäre `data.find(...)` der richtige Zugriff. Bei `data.expansion` kommt `undefined` zurück. Damit bricht die Funktion schon vor dem ersten Vergleich ab. Im Bericht steht dafür `failed`. Die beiden Punktzahlen bleiben leer, weil der Testlauf keine vollständigen Trefferlisten geliefert hat.

Selbst nach dieser Korrektur würde das Beispiel scheitern. Die Eingabe wird zu `f1-score`, im Wörterbuch steht `F1-Score`. Bei `includes` müssten beide Seiten dieselbe Schreibweise verwenden. Genau deshalb schaue ich mir neben dem ersten Fehler auch den Patch an.

Für diesen Versuch habe ich die Dateibeschreibungen ergänzt und gleichzeitig das Ausgabeformat für den Code geändert. Welcher der beiden Schritte geholfen hat, lässt sich aus dem einen Lauf nicht ableiten.

## Was das Modell sehen darf

Der [Agent](../../src/agentlab/coding.py) kann bis zu drei weitere Dateien lesen. Zur Auswahl stehen das Wörterbuch und die drei JavaScript-Module der Suche. Die Artikelsammlung braucht die Suchmaschine für ihre Arbeit. Die 113 Artikel in den Chat zu kopieren würde mir hier vor allem das Kontextfenster füllen.

Für die Dateiauswahl verwende ich eine [strukturierte Antwort von Ollama](https://docs.ollama.com/capabilities/structured-outputs). Den vollständigen Inhalt für `src/release.js` lasse ich als JavaScript ausgeben. Beim [ersten Versuch](https://github.com/werzingerma/agent-eval-lab/actions/runs/51341857599) hatte ich auch für den Code JSON verlangt. Nach 1.536 Tokens war die Antwort noch unvollständig. Ob der Code überhaupt läuft, erfahre ich erst im nächsten Schritt. Einen Shell-Zugriff hat das Modell nicht.

Ein eigener Container probiert „F1-Score“ mit einer leeren Trefferliste aus. Wenn das Modul schon beim Import scheitert oder die Suche keine Treffer mit der Alternative „F1“ liefert, bekommt das Modell einen Hinweis und darf die Datei einmal überarbeiten. Für diesen Teil sind standardmäßig 300 Sekunden vorgesehen. Beim Lauf auf der CPU habe ich das Budget auf 600 Sekunden erhöht.

Danach ist die Lösung abgegeben. Für die Übernahme der Datei und die Bewertung gelten zusammen wieder die 30 Sekunden für die [beiden Container](../../docs/architecture.md). Das Modell sieht weder die erwarteten Treffer noch die Fehler aus der abschließenden Bewertung. Das öffentliche Beispiel kommt auch in den zwölf Fällen vor. Es ist also ein Fall, den der Agent schon vor der Abgabe ausprobieren durfte.

## Selbst ausprobieren

Die [Anleitung](../../docs/setup.md) beschreibt beide Varianten. Mit der ersten kann ich die Tabelle oben ohne Modell nachstellen. Für die zweite brauche ich Ollama und Docker.

```sh
agentlab run --suite wiki-search
agentlab run --runtime docker --model qwen2.5-coder:3b --agent-seconds 600
```

### Was ich im Bericht nachlese

Im Bericht unter `runs/` öffne ich zuerst das **Protokoll**. Hat das Modell das Wörterbuch gelesen? Ist der erste Entwurf beim Beispiel durchgefallen? Die JSONL-Datei enthält die ausgeführten Schritte, Zeitpunkte, Tokenzahlen aus Ollama und Prüfsummen der Entwürfe. Der Patch zeigt die abgegebene Änderung. In `report.json` stehen auch Modellname, Digest, Einstellungen und die einzelnen Fehler.

Ein grüner Workflow heißt hier, dass der Versuch ausgewertet werden konnte. Eine falsche Lösung darf also einen grünen Workflow haben. Entscheidend für die Aufgabe ist `outcome`. Bei `solved` stimmen alle 310 Fälle. Bei `failed` sehe ich nach, welche Anfragen abweichen oder ob das Modul einen Fehler ausgelöst hat. Bei `error` ist der Versuch technisch gescheitert, etwa weil Ollama das Zeitlimit überschritten hat.

## Woher der Code kommt

Der [Stand der Wiki-Suche](https://github.com/werzingerma/wiki-search/tree/a14679399d091b5d96b7a030923a729b9dffc5d4) enthält die Wortsuche, 113 Dokumente und das Wörterbuch. Für die Aufgabe habe ich eine leere Implementierung von `completeEmpty` als Schnittstelle ergänzt. Die Lösung und die erwarteten Listen stammen aus [der späteren Version mit Wörterbuchsuche](https://github.com/werzingerma/wiki-search/tree/5bb3358e6599de08a3837704cd2963ac130009a1).

Normalerweise verwende ich die mitgelieferte Kopie. Liegt das Wiki-Repository neben dem Lab, kann ich den Stand direkt aus Git laden. Dabei kann ich auf meinem aktuellen Branch bleiben. Auch ungespeicherte Änderungen im Arbeitsverzeichnis gelangen so nicht in den Versuch.

```sh
agentlab run --runtime docker --repo ../wiki-search
```

In beiden Fällen vergleicht der Runner die Dateien vor dem Start mit den [SHA-256-Prüfsummen](../../tasks/wiki-search/001-alias-fallback/snapshot.json). In `report.json` kann ich Quelle, Prüfsumme des Snapshots, Image-ID und Limits nachsehen. Wenn ich zusätzlich die Referenzlösung und alle 298 Listen mit der Freigabe vergleichen will, verwende ich den Import im Prüfmodus.

```sh
python scripts/import_fixture.py ../wiki-search --check
```

Ohne `--check` schreibt das Skript die importierten Dateien neu. Dabei liest es die beiden festgelegten Commits direkt aus Git.

[Vergleich mit zwei weiteren Modellen](../models/README.md) · [Alle Versuche](../../README.md#versuche)
