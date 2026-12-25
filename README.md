# Agent Evaluation Lab

[![Lab checks](https://github.com/werzingerma/agent-eval-lab/actions/workflows/check.yml/badge.svg)](https://github.com/werzingerma/agent-eval-lab/actions/workflows/check.yml)

Wie gut muss ein Test sein, damit er eine schlechte Lösung erkennt? Das wollte ich prüfen, bevor ich verschiedene Coding-Agenten auf dieselbe Aufgabe loslasse.

Für den ersten Versuch habe ich einen Fehler aus meiner [Wiki-Suche](https://werzingerma.github.io/#suchprojekt) genommen. Suche ich nach „F1“, finde ich den Artikel zur Klassifikation. Gebe ich „F1-Score“ ein, bleibt die Liste leer. Mit einer einzelnen `if`-Abfrage kann ich genau dieses Beispiel reparieren. Bei „kNN“ habe ich dann aber immer noch dasselbe Problem.

Mit [Phase 10](#phase-10--wie-viel-code-darf-sich-ändern) ist die Versuchsreihe abgeschlossen. Dort geht es um eine Frage, die beim Reparieren der Suchfilter aufkam. Warum soll das Modell eigentlich den Decoder neu schreiben, wenn nur der Encoder ein Leerzeichen falsch behandelt?

### Was ich aus den zehn Versuchen mitnehme

Wenn ich heute einen Fehler mit einem Coding-Agenten bearbeiten würde, würde ich zuerst einen Test schreiben, der den Fehler zeigt. Dann einen zweiten für etwas, das schon funktioniert und beim Umbau leicht kaputtgehen kann. Bei der Suche wäre das zum Beispiel der Rückweg vom fertigen Link zur Liste der Tags.

- [Bei der Wiki-Suche](#phase-01--drei-bekannte-lösungen) reicht ein Sonderfall für „F1-Score“, damit das Beispiel grün wird. Andere Schreibweisen bleiben liegen.
- [Beim Strategievergleich](results/phase-08/README.md) kam in 27 von 54 Versuchen mit Korrekturen jedes Mal derselbe Code zurück. Spätestens beim zweiten identischen Entwurf würde ich mir die Fehlermeldung ansehen.
- [Beim Feedback](results/phase-09/README.md) hat der Hinweis auf zwei fehlende Exporte eine Reparatur ermöglicht. Dasselbe Beispiel hat auch gezeigt, wie leicht eine einzelne grüne Prüfung den Verlust anderer Funktionen verdeckt.
- [Beim Bearbeitungsumfang](results/phase-10/README.md) habe ich die zweite Datei 18-mal neu ausgeben lassen. Kein einziges Mal änderte sich ihr Inhalt.

Die Modelle sind klein und die Aufgaben auf meine Suche zugeschnitten. Was ich davon direkt in andere Projekte mitnehmen kann, ist der Vergleich mit dem Ausgangszustand. Welche Tests waren schon vorher rot, welche hat die Änderung repariert und welche sind erst danach fehlgeschlagen?

## Phase 01 · Drei bekannte Lösungen

Ich lasse dieselbe Aufgabe mit drei kleinen Skriptlösungen laufen. Dadurch weiß ich schon vorher, welche Tests fehlschlagen müssen. Ein Sprachmodell brauche ich für diesen Schritt noch nicht.

| Kontrolle | Änderung | Verhalten | Suchlisten |
| --- | --- | ---: | ---: |
| `noop` | Lässt die ursprüngliche Liste stehen | 6/12 | 291/298 |
| [`partial`](tasks/wiki-search/001-alias-fallback/solutions/partial.js) | Behandelt nur den exakten Text „F1-Score“ | 7/12 | 292/298 |
| [`reference`](tasks/wiki-search/001-alias-fallback/solutions/reference.js) | Verwendet das Wörterbuch bei einer leeren Liste | 12/12 | 298/298 |

Schon ohne eine Zeile zu ändern, stimmen über 97 Prozent der Listen mit der Referenz überein. Das liegt daran, dass die meisten Anfragen gar keine alternative Schreibweise brauchen. Eine einzelne Erfolgsquote hätte mir hier wenig geholfen.

**Gelöst** bedeutet, dass alle Prüfungen bestanden sind. **Erwartet** bedeutet, dass genau die im [Aufgabenformat](tasks/wiki-search/001-alias-fallback/task.yaml) eingetragenen Fälle fehlschlagen. Bei `partial` erwarte ich deshalb „Nein“ und „Ja“. Selbst wenn die Anzahl der Fehler gleich bleibt, fällt ein Tausch der betroffenen Fälle auf.

## Lokal ausprobieren

Ich verwende Python 3.13 und Node.js 22.15. Erforderlich sind Python ab 3.12 und für den lokalen Modus Node.js ab 22.15 mit npm. Im [Docker-Modus](#phase-02--zwei-container-pro-versuch) bringt das Image Node und die Pakete mit. Dort kann ich die npm-Befehle unten überspringen. Alle Befehle laufen im Stammverzeichnis des geklonten Repositories. Für die Installation und den ersten Image-Build brauche ich Internetzugriff.

```sh
git clone https://github.com/werzingerma/agent-eval-lab.git
cd agent-eval-lab
```

Unter Windows mit PowerShell

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c constraints.txt -e ".[dev]"
npm.cmd ci --ignore-scripts
.\.venv\Scripts\agentlab.exe run
```

Unter Linux und macOS

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -c constraints.txt -e ".[dev]"
npm ci --ignore-scripts
agentlab run
```

Mit aktivierter Python-Umgebung kann ich die Aufgabe zuerst lesen und dann einzelne Kontrollen wiederholen.

```sh
agentlab list
agentlab show wiki-search-001
agentlab run --suite wiki-search --agents partial,reference --repeat 2
```

Jeder Aufruf von `run` bekommt einen Ordner unter `runs/`. Im [Markdown-Bericht](src/agentlab/runner.py) sehe ich die betroffenen Anfragen. In `report.json` stehen zusätzlich die erwarteten und tatsächlichen Ergebnisse, die Laufzeit und die Versionen von Python und Node. Für geänderte Dateien gibt es je Versuch einen Patch. Die Berichte bleiben lokal.

## Phase 02 · Zwei Container pro Versuch

Angenommen, ich ändere für „F1-Score“ einfach das Wörterbuch. Die Suche findet den Artikel, aber beim nächsten Versuch startet auch `noop` mit meinem geänderten Wörterbuch. Dann hätte ich ausgerechnet der Kontrolle, die gar nichts tut, den Fehler schon vorher behoben.

Für diese Aufgabe darf deshalb nur `src/release.js` in die Prüfung übernommen werden. Um das auszuprobieren, brauche ich eine laufende Docker-Engine für Linux-Container und die aktivierte Python-Umgebung aus dem ersten Schritt.

```sh
docker build -t agentlab-node:phase10 .
agentlab run --runtime docker --repeat 2
```

Bei drei Kontrollen und zwei Wiederholungen sind das sechs Versuche. Pro Versuch starte ich zwei kurzlebige Container.

1. **Lösung erstellen.** Der erste Container bekommt sechs Dateien, die [Aufgabe](tasks/wiki-search/001-alias-fallback/prompt.md) und die ausgewählte Skriptänderung. Bei `noop` bleibt die Datei unverändert. Python liest die Lösungsdatei zurück und speichert bei Änderungen einen Diff.
2. **Lösung ausführen.** Der zweite Container startet wieder mit dem ursprünglichen Stand. Python ersetzt nur die Lösungsdatei und übergibt die Testeingaben. Node führt [zwölf gezielte Fälle](tasks/wiki-search/001-alias-fallback/checks/contract.json) aus und liefert für 298 Suchanfragen die ersten fünf Treffer in ihrer Reihenfolge zurück.

Die Auswertung mache ich in [Python](src/agentlab/grading.py). Die erwarteten Treffer bleiben dort. Ein Detail bei den zwölf Fällen finde ich wichtig. Wenn die Suche schon Treffer hat, prüfe ich auch die übergebene Liste nach dem Aufruf. Eine Funktion kann das richtige Ergebnis zurückgeben und gleichzeitig die ursprüngliche Reihenfolge im Aufrufer kaputtmachen.

Beide Container teilen sich ein Zeitbudget von 30 Sekunden. Jeder bekommt maximal eine CPU, 256 MiB RAM und 64 Prozesse bzw. Threads. Das [Arbeitsverzeichnis](src/agentlab/sandbox.py) liegt in einem 16 MiB großen tmpfs. Das Root-Dateisystem ist schreibgeschützt. Es gibt keinen eingebundenen Projektordner und außer Loopback kein Netzwerk. Bei einem Abbruch versucht der Runner, den betroffenen Container anhand seines eindeutigen Namens zu entfernen. Ein Timeout zählt als Lauffehler.

Ohne `--runtime docker` laufen die bekannten Skripte weiterhin lokal in getrennten temporären Verzeichnissen mit meinen Benutzerrechten. Dort gilt nur das Zeitlimit. Wenn ich Docker ausdrücklich angebe und die Engine oder das Image fehlt, bricht der Start ab.

Die 298 Listen prüfen, ob sich das Verhalten gegenüber der freigegebenen Suche geändert hat. Auch ein bekannter Fehlalarm kann dabei genau der Referenz entsprechen. Die Relevanz der Antworten habe ich im [Suchprojekt](https://github.com/werzingerma/wiki-search/blob/main/results/final.md) separat ausgewertet.

## Phase 03 · Kann ein Modell den Fehler selbst beheben?

Bei `partial` habe ich die Abkürzung selbst eingebaut. Mich interessiert, ob ein Modell von allein auf dieselbe Idee kommt. Dafür bekommt es den Fehlerbericht zu „F1-Score“ und die leere Funktion. Was „kNN“ mit dem Problem zu tun hat, kann es beim Lesen des Wörterbuchs herausfinden.

Für den ersten Versuch verwende ich [Qwen2.5-Coder mit drei Milliarden Parametern](https://ollama.com/library/qwen2.5-coder:3b). Ich brauche dafür eine laufende Ollama-Instanz auf `127.0.0.1:11434`, die Python-Umgebung aus Phase 01 und Docker für Linux-Container. Wer das alte Image aus Phase 02 hat, muss es neu bauen.

```sh
docker build -t agentlab-node:phase10 .
ollama pull qwen2.5-coder:3b
agentlab run --runtime docker --model qwen2.5-coder:3b --agent-seconds 600
```

Alternativ kann ich auf GitHub unter [Ollama experiment](https://github.com/werzingerma/agent-eval-lab/actions/workflows/model.yml) auf **Run workflow** klicken. Dort läuft Ollama auf dem Linux-Runner. Das Modell wird nur für diesen Versuch heruntergeladen. Die normalen Tests bei einem Push verwenden feste Antworten, damit sie auch dann laufen, wenn der Modellserver ausfällt.

### Was das Modell entscheiden darf

Der [Agent](src/agentlab/coding.py) kann bis zu drei weitere Dateien lesen. Zur Auswahl stehen das Wörterbuch und die drei JavaScript-Module der Suche. Die Artikelsammlung braucht die Suchmaschine für ihre Arbeit. Die 113 Artikel in den Chat zu kopieren würde mir hier vor allem das Kontextfenster füllen.

Für die Dateiauswahl verwende ich eine [strukturierte Antwort von Ollama](https://docs.ollama.com/capabilities/structured-outputs). Den vollständigen Inhalt für `src/release.js` lasse ich als JavaScript ausgeben. Beim [ersten Versuch](https://github.com/werzingerma/agent-eval-lab/actions/runs/51341857599) hatte ich auch für den Code JSON verlangt. Nach 1.536 Tokens war die Antwort noch unvollständig. Ob der Code überhaupt läuft, erfahre ich erst im nächsten Schritt. Einen Shell-Zugriff hat das Modell nicht.

Ein eigener Container probiert „F1-Score“ mit einer leeren Trefferliste aus. Wenn das Modul schon beim Import scheitert oder die Suche keine Treffer mit der Alternative „F1“ liefert, bekommt das Modell einen Hinweis und darf die Datei einmal überarbeiten. Für diesen Teil sind standardmäßig 300 Sekunden vorgesehen. Auf der CPU gebe ich dem Modell im Beispiel etwas mehr Zeit.

Danach ist die Lösung abgegeben. Für die Übernahme der Datei und die Bewertung gelten zusammen wieder die 30 Sekunden aus Phase 02. Das Modell sieht weder die erwarteten Treffer noch die Fehler aus der abschließenden Bewertung. Das öffentliche Beispiel kommt auch in den zwölf Fällen vor. Es ist also ein Fall, den der Agent schon vor der Abgabe ausprobieren durfte.

### Was ich nach einem Lauf nachsehe

Im Bericht unter `runs/` öffne ich zuerst das **Protokoll**. Hat das Modell das Wörterbuch gelesen? Ist der erste Entwurf beim Beispiel durchgefallen? Die JSONL-Datei enthält die ausgeführten Schritte, Zeitpunkte, Tokenzahlen aus Ollama und Prüfsummen der Entwürfe. Der Patch zeigt die abgegebene Änderung. In `report.json` stehen auch Modellname, Digest, Einstellungen und die einzelnen Fehler.

Ein grüner Workflow heißt hier, dass der Versuch ausgewertet werden konnte. Eine falsche Lösung darf also einen grünen Workflow haben. Entscheidend für die Aufgabe ist `outcome`. Bei `solved` stimmen alle 310 Fälle. Bei `failed` sehe ich nach, welche Anfragen abweichen oder ob das Modul einen Fehler ausgelöst hat. Bei `error` ist der Versuch technisch gescheitert, etwa weil Ollama das Zeitlimit überschritten hat.

### Der erste abgegebene Patch

Im [Lauf mit Qwen2.5-Coder 3B](https://github.com/werzingerma/agent-eval-lab/actions/runs/51343090025) hat das Modell genau eine Datei angefordert, das Wörterbuch. Nach knapp 40 Sekunden fiel der erste Entwurf beim Beispiel durch. Nach insgesamt 60,9 Sekunden lag das Ergebnis der zweiten Fassung vor.

Die Stelle, an der die Suche abbricht, sieht auf den ersten Blick plausibel aus.

```js
const expandedQuery = data.expansion.find(row => row.includes(query.toLowerCase()))
```

In [expansion.json](tasks/wiki-search/001-alias-fallback/fixture/data/expansion.json) steht ganz außen aber schon ein Array. Der Import heißt `data`, also wäre `data.find(...)` der richtige Zugriff. Bei `data.expansion` kommt `undefined` zurück. Damit bricht die Funktion schon vor dem ersten Vergleich ab. Im Bericht steht dafür `failed`. Die beiden Punktzahlen bleiben leer, weil der Testlauf keine vollständigen Trefferlisten geliefert hat.

Selbst nach dieser Korrektur würde das Beispiel scheitern. Die Eingabe wird zu `f1-score`, im Wörterbuch steht `F1-Score`. Bei `includes` müssten beide Seiten dieselbe Schreibweise verwenden. Genau deshalb schaue ich mir neben dem ersten Fehler auch den Patch an.

Für diesen Versuch habe ich die Dateibeschreibungen ergänzt und gleichzeitig das Ausgabeformat für den Code geändert. Welcher der beiden Schritte geholfen hat, lässt sich aus dem einen Lauf nicht ableiten.

## Phase 04 · Drei Modelle, dieselbe Aufgabe

**[Zum ersten Vergleich mit allen sechs Messungen](results/phase-04/README.md)** · Jedes Modell hat in beiden Runden denselben Patch abgegeben. Die Fehler reichen vom falschen Importpfad bis zum Zugriff auf das Wörterbuch.

Wenn Qwen2.5-Coder an einer Stelle hängen bleibt, an der die allgemeine Variante weiterkommt, möchte ich wissen, welche Dateien sich die beiden vorher angesehen haben. Deshalb liegen die Schritte und der abgegebene Patch direkt neben dem Vergleich. Die kleinere Coder-Variante nehme ich dazu, weil ich wissen will, ob mir für diese Aufgabe auch ein kleineres Modell reicht.

Für den [Workflow auf GitHub](https://github.com/werzingerma/agent-eval-lab/actions/workflows/model.yml) wähle ich unter **Run workflow** den Modus **benchmark**. Der Modus **single** startet weiter den Einzelversuch aus Phase 03. Lokal verwende ich dieselbe Python-Umgebung und dasselbe Docker-Image wie dort.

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

## Phase 05 · Was bringt ein weiterer Versuch?

**[Zum Strategievergleich mit allen 15 Abgaben](results/phase-05/README.md)** · Bei 13 von 21 Korrekturen hat das Modell eine Fassung wiederholt, die es im selben Versuch schon einmal geschrieben hatte.

In Phase 04 hat jedes Modell den Fehlerbericht zu „F1-Score“ bekommen und durfte einmal nachbessern. Am Ende hatte ich drei kaputte Lösungen. Aber waren die ersten Entwürfe vielleicht besser? Und was passiert, wenn ich das Modell nach dem zweiten Fehler weiterarbeiten lasse?

| Strategie | Was vor der Abgabe passiert | Max. Entwürfe |
| --- | --- | ---: |
| `direct` | Das Modell bekommt die Aufgabe und den Inhalt der zu ändernden Datei. | 1 |
| `inspect` | Es darf zusätzlich bis zu drei Dateien aus dem Snapshot auswählen und lesen. | 1 |
| `feedback` | Das öffentliche Beispiel läuft einmal. Bei einem Fehler darf das Modell nachbessern. Das ist der Ablauf aus Phase 04. | 2 |
| `iterate` | Der Runner wiederholt den Test nach einer Korrektur, solange noch ein weiterer Entwurf erlaubt ist. | 4 |
| `plan` | Wie bei `iterate`, zusätzlich schreibt das Modell vor dem ersten Entwurf bis zu drei kurze Umsetzungsschritte auf. | 4 |

Bei `inspect` und `feedback` vergleiche ich zuerst die Prüfsummen der ersten Entwürfe. Stimmen sie überein, zeigen mir die Unterschiede zwischen den beiden abgegebenen Patches, was sich nach der Fehlermeldung geändert hat. In der JSON-Auswertung stehen die Prüfsummen unter `drafts` und die Ergebnisse des öffentlichen Beispiels unter `previews`.

Im Vergleichsbericht steht zum Beispiel **A → B → A → B**. Das bedeutet, dass der dritte Entwurf wieder mit dem ersten übereinstimmt und der vierte mit dem zweiten. Die Buchstaben beginnen bei jedem Versuch von vorn.

Sobald das Beispiel klappt, endet die Korrekturschleife. Das kann zu früh sein. Die Teillösung aus Phase 01 schafft „F1-Score“ und fällt bei „  f1-SCORE  “ durch. Im [Docker-Test](tests/test_docker.py) lasse ich deshalb nach einer kaputten ersten Fassung genau diese Teillösung abgeben. Der Agent soll aufhören, obwohl erst sieben der zwölf Verhaltensprüfungen bestehen. Die Ergebnisse der vollständigen Prüfung bekommt er erst gar nicht in den Chat.

### Selbst ausprobieren

Für den ersten Befehl reicht ein lokal installiertes Modell. Ich verwende die Umgebung aus Phase 03. Der Vergleich startet die Container automatisch.

```sh
agentlab compare --model qwen2.5-coder:3b --strategy direct --strategy inspect --strategy feedback --strategy iterate --strategy plan --repeat 1
agentlab compare --model qwen2.5-coder:3b --strategy inspect --strategy feedback --repeat 2
agentlab run --runtime docker --model qwen2.5-coder:3b --strategy plan --agent-seconds 600
```

Mit mehreren `--model`-Angaben läuft jede ausgewählte Strategie mit jedem Modell. Ohne Strategie bleibt `feedback` voreingestellt. Auf [GitHub](https://github.com/werzingerma/agent-eval-lab/actions/workflows/model.yml) wähle ich **Run workflow → strategies**. Jedes der drei Modelle aus Phase 04 bekommt einen eigenen Linux-Runner, auf dem alle fünf Varianten nacheinander laufen. Die drei Artefakte enthalten jeweils einen Vergleich und die zugehörigen Patches und Protokolle.

Jede Variante hat insgesamt 600 Sekunden für die Arbeit am Code. Das Zeitbudget startet bei einer Korrektur nicht neu. Die zusätzlichen Modellaufrufe kosten Tokens und Zeit. Für die Schlussprüfung gelten immer dieselben 30 Sekunden. In der Spalte **Testwerte** sehe ich, wie viele Abgaben überhaupt vollständige Zahlen für beide Testgruppen geliefert haben.

## Phase 06 · Was hilft bei einem falschen Import?

**[Zum Vergleich mit und ohne Werkzeuge](results/phase-06/README.md)** · Der Parser hätte 12 der 13 früheren Abbrüche vorab beanstandet. In den neuen Versuchen hat keines der drei Modelle die Aufgabe gelöst.

In Phase 05 hat ein Modell viermal hintereinander versucht, eine Datei namens `profiles.js` zu laden. Die Fehlermeldung hat ihm jedes Mal gesagt, dass es die Datei nicht gibt. Was mir an der Stelle gefehlt hätte, ist der Hinweis, wo `profiles` tatsächlich definiert ist.

Für den nächsten Versuch habe ich die Strategie `tools` ergänzt. Sie beginnt wie `iterate`. Das Modell wählt Dateien aus und schreibt den ersten Entwurf. Erst danach greift der Runner ein.

### Was der Agent zu sehen bekommt

Ein [kleines JavaScript-Modul](src/agentlab/diagnostics.mjs) liest den Entwurf mit Acorn, ohne ihn auszuführen. Es prüft die Syntax, die statischen Importpfade, die angeforderten Exporte und die Angabe des Typs bei JSON-Imports. Dann sucht es nach Namen aus der Aufgabe und dem Entwurf in den freigegebenen Quelldateien. Bei `profiles` und `keywordSearch` kommen zum Beispiel diese Hinweise zurück.

```js
import { profiles } from './search.js'
import { keywordSearch } from './keyword.js' // function keywordSearch(engine, query, profile = 'full')
```

Das zweite Beispiel finde ich besonders hilfreich. Auch bei richtigem Pfad kann ich die Suche falsch aufrufen, etwa wenn ich direkt mit der Suchanfrage anfange und den Index vergesse.

Bei einem Fehler bekommt das Modell die Diagnose und passende Deklarationen. Ein Entwurf, der die statische Prüfung besteht, darf das öffentliche Beispiel ausprobieren, solange noch eine Korrektur möglich ist. Die letzte Fassung wird ebenfalls statisch geprüft. Ist sie fehlerhaft, übernimmt der Runner die jüngste Fassung ohne statischen Befund, sofern es eine gibt. Die endgültige Bewertung läuft immer getrennt.

### Wenn der Agent denselben Fehler wiederholt

Die [Korrekturschleife](src/agentlab/coding.py) merkt sich Prüfsummen und Fehlermeldungen für genau einen Versuch. Bei identischem Code kann sie das Prüfergebnis wiederverwenden. Bei einer Wiederholung startet sie für die nächste Korrektur einen frischen Chat. Die Aufgabe bleibt gleich. Hinzu kommen kurze Quellausschnitte und die Diagnose. Wenn nach dem Neustart erneut eine bekannte Fassung auftaucht, bricht der Runner die Schleife ab.

Im JSON-Bericht des Vergleichs stehen die Ereignisse unter `tool_events`. Bei `diagnose` sehe ich die Beanstandungen und gefundenen Namen. `duplicate` markiert eine bekannte Fassung. Bei `restart` steht der Grund für den neuen Chat. Die Prüfsumme unter `submit` zeigt, welche Fassung wirklich bewertet wurde.

Der Abgleich ist auf die Module dieser Aufgabe zugeschnitten. Er prüft beispielsweise keine dynamischen Imports und kann auch nicht erkennen, ob eine Funktion die richtigen Treffer zurückgibt. Dafür brauche ich weiterhin die zwölf Verhaltensprüfungen und 298 Suchlisten.

### Vergleich starten

Das Docker-Image aus den früheren Phasen enthält den Parser noch nicht. Mit der Python-Umgebung aus Phase 01 und dem Modell aus Phase 03 starte ich beide Varianten so.

```sh
docker build -t agentlab-node:phase10 .
agentlab compare --model qwen2.5-coder:3b --strategy iterate --strategy tools --repeat 1 --agent-seconds 600
```

Auf [GitHub](https://github.com/werzingerma/agent-eval-lab/actions/workflows/model.yml) führt **Run workflow → tools** diesen Vergleich mit allen drei Modellen aus. Pro Variante sind vier Entwürfe und insgesamt 600 Sekunden für die Arbeit am Code erlaubt. Auch ein Neustart zählt zu diesem Budget. Für die Schlussprüfung bleiben 30 Sekunden. Der Workflow `strategies` wiederholt weiterhin die fünf Varianten aus Phase 05. Lokal nimmt `--all-strategies` auch `tools` mit.

## Phase 07 · Sieben Aufgaben rund um die Suche

Bei der ersten Aufgabe konnte ein Modell schon am Import der Suchfunktion hängen bleiben. Mich interessiert, was passiert, wenn der nötige Code direkt vor ihm liegt. Dafür habe ich sieben kleine JavaScript-Übungen geschrieben. Jede startet mit einem eigenen Stand. Ich kann die Reihenfolge also ändern, ohne dass eine kaputte Lösung den nächsten Versuch beeinflusst.

In [beiden Durchgängen](results/phase-07/README.md) haben die zwei 3B-Modelle den Seitenzähler repariert. Keine andere Aufgabe war komplett gelöst. Am meisten habe ich aus den geschriebenen Tests mitgenommen. Ein Entwurf hat alle fünf fehlerhaften Varianten erkannt und trotzdem keinen einzigen sinnvollen Vergleich gemacht.

| Aufgabe | Was ich prüfen will | Fälle |
| --- | --- | ---: |
| [Seiten zählen](tasks/workshop/page/prompt.md) | Bei 20 Treffern und 10 pro Seite brauche ich zwei Seiten. Was passiert bei null Treffern? | 7 |
| [Markierungen zusammenführen](tasks/workshop/merge/prompt.md) | Zwei Treffer können direkt aneinandergrenzen. Erst bei einer echten Überschneidung darf ich sie zusammenfassen. | 8 |
| [Tags ergänzen](tasks/workshop/tags/prompt.md) | „AI“ und „ai“ meinen dasselbe. Die erste Schreibweise soll im Filter stehen bleiben. | 7 |
| [Formatierung auslagern](tasks/workshop/format/prompt.md) | Verwenden Link und Anker nach dem Umbau wirklich dieselbe Funktion? | 7 |
| [Tests schreiben](tasks/workshop/tests/prompt.md) | Erkennen die Tests auch, wenn die richtige Liste zurückkommt und die Eingabe dabei verändert wird? | 7 |
| [Titel nachladen](tasks/workshop/lookup/prompt.md) | Wie oft muss ich durch die Tabelle gehen, wenn dieselbe ID dreimal auftaucht? | 7 |
| [Filter in Links speichern](tasks/workshop/filters/prompt.md) | Zwei Dateien müssen zusammenpassen. Aus „C++“ wird im Link „C%2B%2B“ und beim Öffnen wieder „C++“. | 8 |

Beim Refactoring könnte ich an beiden Stellen denselben Ausdruck stehen lassen. Die normalen Beispiele wären trotzdem grün. Deshalb ersetze ich in einer Kopie die neue Funktion durch eine, die immer denselben Testwert liefert. Taucht der Wert im Link und im Anker auf, verwenden beide den Helfer. Der Versuch setzt die in der Aufgabe verlangten Funktionsdeklarationen voraus.

Für die Testaufgabe bekommt die geschriebene Prüffunktion nacheinander sieben Varianten von `take`. Fünf haben jeweils einen Fehler. Zwei sind korrekt, einmal mit `slice` und einmal mit `filter`. Damit fällt auch ein Test auf, der grundsätzlich alles ablehnt. Bei der Performance-Aufgabe zähle ich mit einem Proxy die Lesezugriffe auf die Zeilen. Das prüft das vorgegebene Zugriffslimit für diese Eingaben. Wie viel Zeit eine große Tabelle spart, müsste ich separat messen.

### Selbst ausprobieren

```sh
agentlab list
agentlab show workshop-filters
agentlab run --suite workshop
docker build -t agentlab-node:phase10 .
agentlab run --suite workshop --runtime docker --model qwen2.5-coder:3b --strategy direct
```

Ohne Modell erwarte ich 21 Kontrollläufe. Pro Aufgabe müssen die Ausgangsversion und die Teillösung an den vorher festgelegten Fällen scheitern. Die Referenz muss alle Fälle bestehen. Im Bericht stehen die einzelnen Fehler und der Patch. Für die Übungen liegen alle Ausgangsdateien mit Prüfsummen im [Katalog](tasks/workshop). Die Option `--repo` gehört zur ursprünglichen Wiki-Aufgabe.

Auf GitHub startet **Run workflow → workshop** im [Ollama-Experiment](.github/workflows/model.yml) drei getrennte Läufe. Jedes Modell hat pro Aufgabe 300 Sekunden und einen Entwurf. Bei den Filtern frage ich beide Dateien nacheinander im selben Chat ab. Zum Schluss prüft der Runner beide zusammen. Die Zeiten verschiedener Runner sind nur bedingt vergleichbar.

Bei diesen Übungen sind alle Quelldateien schon im ersten Prompt. Deshalb haben `inspect` und `direct` hier dieselben Informationen. Die Strategien mit Feedback sehen vor der Abgabe nur das erste Beispiel aus der Aufgabenstellung. Bei `tools` prüfe ich zusätzlich Syntax und Exportnamen. Die Schwierigkeitsgrade im Katalog sind meine Einschätzung.

Seit Phase 07 unterscheide ich bei allen Modellversuchen zwei Fälle. Meldet Ollama am Ende der Antwort ausdrücklich `done_reason: length`, hat das Modell sein Budget aufgebraucht. Der Versuch zählt als ungelöst und bekommt keine Testwerte. Der Runner verwirft den unvollständigen Code. Bricht die Übertragung ab oder fehlt die Abschlussmeldung, bleibt das ein Lauffehler.

## Phase 08 · Was bringt die Korrektur?

Das kleine Coder-Modell zieht mit einer Korrektur mit den beiden größeren Modellen im direkten Durchgang gleich. Alle drei schaffen dann den Seitenzähler. Was mir mehr aufgefallen ist, steht im [Versuchsbericht](results/phase-08/README.md). In 27 von 54 Versuchen mit Korrekturen hat das Modell immer wieder exakt denselben Code geschrieben.

Wenn ein Modell mit drei Versuchen mehr Aufgaben löst als mit einem, würde ich erst mal sagen, dass die Korrektur geholfen hat. In Phase 07 kamen aber schon beim Wiederholen desselben Prompts unterschiedliche Lösungen heraus. Vielleicht war der erste Entwurf beim zweiten Durchgang einfach besser.

Deshalb merke ich mir jetzt den ersten vollständigen Entwurf pro Versuch. Erst wenn der Chat vorbei ist, lasse ich die ganze Testsuite auf die Abgabe und auf den ersten Entwurf los. Bei identischem Code reicht eine Auswertung. So kann ich zum Beispiel sehen, ob eine Korrektur zwar den öffentlichen Beispielfall repariert, aber einen anderen Test kaputt macht. Die zusätzliche Prüfung zählt nicht zur gemessenen Laufzeit.

| Strategie | Vor dem ersten Entwurf | Danach |
| --- | --- | --- |
| `direct` | Aufgabe und alle Ausgangsdateien | Sofort abgeben |
| `feedback` | Wie bei `direct` | Bei einem Fehler im öffentlichen Beispiel einmal korrigieren |
| `iterate` | Wie bei `direct` | Bis zu drei Korrekturen am selben Beispiel |
| `plan` | Erst ein bis drei Schritte aufschreiben | Wie bei `iterate` |
| `tools` | Wie bei `direct` | Syntax und Exportnamen prüfen, dann das Beispiel ausführen. Bis zu drei Korrekturen, bei wiederholten Fehlern kann der Chat neu starten |

Wenn das Beispiel passt, endet die Korrektur. Ein grünes Beispiel sagt also noch nichts darüber aus, ob der Rest funktioniert. Die Werkzeuge dürfen bei einem kaputten letzten Entwurf auf eine frühere, statisch gültige Fassung zurückgreifen. Die Dateiauswahl aus `inspect` entfällt, weil bei diesen Aufgaben alle Dateien schon offen sind.

### Vergleich wiederholen

Im [Workflow](https://github.com/werzingerma/agent-eval-lab/actions/workflows/model.yml) startet `workshop-strategies` alle 15 Kombinationen aus drei Modellen und fünf Strategien. Jeder Job bearbeitet alle sieben Aufgaben. Lokal kann ich mit einem Modell anfangen.

```sh
agentlab compare --suite workshop --model qwen2.5-coder:1.5b --strategy direct --strategy feedback --strategy iterate --strategy plan --strategy tools --repeat 1 --agent-seconds 600
```

An `agentlab workshop-report` übergebe ich den erzeugten Vergleichsordner, mehrere einzelne Laufordner oder die heruntergeladenen ZIP-Archive. Der Befehl erzeugt einen neuen Ordner mit einer Tabelle und allen Einzelwerten. Für den Vergleich mit einer einzigen Korrekturrunde reichen diese zwei Archive aus demselben Lauf.

```sh
agentlab workshop-report phase08-coder-small-direct.zip phase08-coder-small-feedback.zip
```

Für den Bericht brauche ich pro Modell einmal `direct` und dieselben weiteren Strategien. Jede Aufgabe muss genau einmal vorkommen. Bei unterschiedlichen Modellständen unter demselben Namen, anderen Aufgaben, veränderten Tests oder abweichenden Budgets bricht die Auswertung ab.

## Phase 09 · Welche Rückmeldung hilft?

In [Phase 08](results/phase-08/README.md) hat das kleine Modell den Seitenzähler nach einem kurzen Hinweis repariert. Mit zusätzlichen Werkzeugen kam dreimal derselbe Fehler zurück. Diesmal möchte ich genauer wissen, was in der Rückmeldung stehen sollte.

Im [Versuchsbericht](results/phase-09/README.md) zeige ich unter anderem, wie das größere Coder-Modell zwei fehlende Funktionen wieder eingebaut und dabei den Export der dritten entfernt hat. Mit drei Beispielen oder einer automatischen Diagnose bekam es das ganze Modul hin.

Ich lasse jedes Modell pro Aufgabe genau einen ersten Entwurf schreiben. Dann prüfe ich das Beispiel aus der Aufgabenstellung und zwei weitere öffentliche Fälle. Sobald mindestens einer fehlschlägt, kopiere ich den bisherigen Chat fünfmal. Jeder Chat bekommt eine Rückmeldung und genau eine Gelegenheit, die Dateien zu überarbeiten.

| Variante | Was im Chat ankommt |
| --- | --- |
| `basic` | Nur die Meldung, dass ein Test fehlgeschlagen ist |
| `values` | Eingabe, Soll und Ist des ersten fehlgeschlagenen Beispiels |
| `rule` | Dieselben Werte und ein passender Satz aus den Anforderungen, den ich pro Beispiel vorbereitet habe |
| `examples` | Eingaben, Soll und Ist aller drei Beispiele, auch der bestandenen |
| `diagnosis` | Dieselben Werte wie bei `values` und eine automatisch ermittelte Diagnose, etwa ein fehlender Export oder die erste abweichende Zeichenposition |

Bestehen alle drei Beispiele, bleibt der Entwurf in allen Varianten stehen. Die zusätzlichen Beispiele fließen nicht in die Wertung ein. Nach der letzten Korrektur prüft der Runner die ursprünglichen 51 Fälle. Sieben davon kennt das Modell aus den Aufgabenstellungen. Für die anderen 44 kann ich separat nachsehen, ob eine Korrektur auch bei unbekannten Eingaben hilft.

### Selbst ausprobieren

Mit Docker und lokal installiertem Ollama kann ich den Vergleich erst einmal auf den Seitenzähler und das Refactoring beschränken.

```sh
docker build -t agentlab-node:phase10 .
agentlab feedback-lab --model qwen2.5-coder:1.5b --tasks page,format
```

Ohne `--tasks` läuft der ganze Workshop. Der [GitHub-Workflow](https://github.com/werzingerma/agent-eval-lab/actions/workflows/model.yml) verteilt bei `workshop-feedback` die sieben Aufgaben pro Modell auf vier Jobs. Die fünf Korrekturen einer Aufgabe bleiben zusammen. In den Laufordnern stehen die Entwürfe als JSON, die Protokolle der Modellaufrufe und das Ergebnis.

Für den Gesamtbericht übergebe ich `agentlab feedback-report` die Laufordner oder ZIP-Archive. Pro Modell brauche ich alle sieben Aufgaben genau einmal. Das folgende Beispiel liest die heruntergeladenen Archive in PowerShell.

```powershell
$archives = (Get-ChildItem -File -Filter 'phase09-*.zip').FullName
agentlab feedback-report @archives
```

Der Befehl prüft die Entwürfe und Protokolle, führt dabei keinen Modellcode aus und legt die Ergebnisse in einem neuen Ordner unter `runs` ab.

## Phase 10 · Wie viel Code darf sich ändern?

Im [Abschlussbericht](results/phase-10/README.md) stehen der Modellvergleich, der Gegencheck mit Git und der erneute Versuch mit den kaputten Filtern aus Phase 09. Die [Einzeltabellen](results/phase-10/comparison.md) zeigen jede Aufgabe pro Modell.

In [Phase 09](results/phase-09/README.md) hat das Modell aus einem kleinen Fehler beim Schreiben eines Links einen zweiten Fehler beim Lesen gemacht. Darum schaue ich mir zum Abschluss an, was passiert, wenn ich den Bereich einschränke, den das Modell bearbeiten darf.

Für den Versuch habe ich sechs Funktionen aus der Suche auf [zwei Dateien](tasks/edits/src) verteilt. In jede Aufgabe baue ich genau einen [Fehler](tasks/edits/cases.json) ein. Zum Beispiel gewinnt beim Nachladen eines Titels plötzlich die letzte Zeile mit derselben ID. Das Modell bekommt beide Dateien, die betroffene Funktion, die Anforderung und einen fehlgeschlagenen Beispielaufruf. Die Fehlersuche nach der richtigen Datei ist hier schon erledigt.

| Variante | Was der Runner übernimmt |
| --- | --- |
| `full` | Erst die komplette betroffene Datei und dann die zweite Datei aus demselben Chat |
| `file` | Nur die erste Datei aus genau diesem Vorschlag |
| `function` | Eine einzeln angeforderte Funktionsdeklaration. Acorn prüft den Namen und bestimmt die Stelle zum Einsetzen. |
| `diff` | Einen separat angeforderten Unified Diff für die betroffene Datei. Der Runner prüft Pfade, Zeilennummern, Kontext und Zeilenzahlen im Speicher. |
| `rollback` | Den Vorschlag aus `full`, solange kein zuvor grünes öffentliches Beispiel fehlschlägt. Sonst bleiben beide Dateien im Ausgangszustand. |

Pro Funktion gibt es ein öffentliches Beispiel und drei weitere Fälle. Von den sechs öffentlichen Beispielen ist vor der Reparatur genau eines rot. Für die Rücknahme zählt jeder neu aufgetretene Fehler, auch wenn das Modell dafür den ursprünglichen behoben hat. Die 18 weiteren Fälle laufen erst nach dieser Entscheidung. Vollständig gelöst ist eine Aufgabe bei 24 bestandenen Fällen.

### Selbst ausprobieren

```sh
docker build -t agentlab-node:phase10 .
agentlab edit-lab --model qwen2.5-coder:3b --task encodeTags
```

Ohne `--task` läuft das ganze Paket. Ein Laufordner enthält die Modellantworten, die tatsächlich geprüften Dateien und die Ergebnisse. Mit `agentlab edit-report` kann ich vollständige Laufordner oder mehrere ZIP-Archive zusammenfassen. Auf GitHub startet `workshop-edits` im [Workflow](https://github.com/werzingerma/agent-eval-lab/actions/workflows/model.yml) sechs Aufgaben für jedes der drei Modelle. So lese ich die heruntergeladenen Archive in PowerShell ein.

```powershell
$archives = (Get-ChildItem -File -Filter 'phase10-*.zip').FullName
agentlab edit-report @archives
```

Mit `python scripts/replay_edits.py` kann ich die archivierten Diffs zusätzlich mit Git prüfen und die Filteraufgabe aus Phase 09 nachspielen. Git arbeitet dabei in einem temporären Verzeichnis. Die abgegebenen JavaScript-Module laufen in Docker. Für diese Wiederholung brauche ich kein Modell.

## Woher der Code kommt

Der [Ausschnitt aus Phase 09](https://github.com/werzingerma/wiki-search/tree/a14679399d091b5d96b7a030923a729b9dffc5d4) enthält die Wortsuche, 113 Dokumente und das Wörterbuch. Für die Aufgabe habe ich eine leere Implementierung von `completeEmpty` als Schnittstelle ergänzt. Die Lösung und die erwarteten Listen stammen aus [Phase 10](https://github.com/werzingerma/wiki-search/tree/5bb3358e6599de08a3837704cd2963ac130009a1).

Normalerweise verwende ich die mitgelieferte Kopie. Liegt das Wiki-Repository neben dem Lab, kann ich den Stand direkt aus Git laden. Dabei kann ich auf meinem aktuellen Branch bleiben. Auch ungespeicherte Änderungen im Arbeitsverzeichnis gelangen so nicht in den Versuch.

```sh
agentlab run --runtime docker --repo ../wiki-search
```

In beiden Fällen vergleicht der Runner die Dateien vor dem Start mit den [SHA-256-Prüfsummen](tasks/wiki-search/001-alias-fallback/snapshot.json). In `report.json` kann ich Quelle, Prüfsumme des Snapshots, Image-ID und Limits nachsehen. Wenn ich zusätzlich die Referenzlösung und alle 298 Listen mit der Freigabe vergleichen will, verwende ich den Import im Prüfmodus.

```sh
python scripts/import_fixture.py ../wiki-search --check
```

Ohne `--check` schreibt das Skript die importierten Dateien neu. Dabei liest es die beiden festgelegten Commits direkt aus Git.

## Tests und Grenzen

```sh
python -m pytest -q
ruff check src scripts tests
ruff format --check src scripts tests
```

Der Exit-Code der CLI ist 0 bei erwarteten Kontrollläufen oder ausgewerteten Modellversuchen, 1 bei Abweichungen der Kontrollen oder Lauffehlern und 2 bei ungültigen Argumenten, fehlerhafter Konfiguration oder fehlenden Voraussetzungen. [GitHub Actions](.github/workflows/check.yml) führt je zwei Durchgänge lokal und in Docker aus. Die [Docker-Tests](tests/test_docker.py) prüfen auf Linux mit cgroup v2 die wirksamen Limits, die Trennung der Arbeitsverzeichnisse und das Aufräumen nach einem absichtlich ausgelösten Timeout. Nach dem Image-Build kann ich sie in Bash separat starten.

```sh
AGENTLAB_DOCKER_TESTS=1 python -m pytest -q tests/test_docker.py
```

Die Testfälle stehen öffentlich im Repository. Eine Lösung könnte sich die Antworten merken. Außerdem läuft der Lösungscode im selben Node-Prozess wie die Abfragen und könnte dessen Ausgabe manipulieren. Für beliebige fremde Patches würde ich diesen Aufbau deshalb noch nicht verwenden.
