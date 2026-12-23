# Agent Evaluation Lab

[![Lab checks](https://github.com/werzingerma/agent-eval-lab/actions/workflows/check.yml/badge.svg)](https://github.com/werzingerma/agent-eval-lab/actions/workflows/check.yml)

Wie gut muss ein Test sein, damit er eine schlechte Lösung erkennt? Das wollte ich prüfen, bevor ich verschiedene Coding-Agenten auf dieselbe Aufgabe loslasse.

Für den ersten Versuch habe ich einen Fehler aus meiner [Wiki-Suche](https://werzingerma.github.io/#suchprojekt) genommen. Suche ich nach „F1“, finde ich den Artikel zur Klassifikation. Gebe ich „F1-Score“ ein, bleibt die Liste leer. Mit einer einzelnen `if`-Abfrage kann ich genau dieses Beispiel reparieren. Bei „kNN“ habe ich dann aber immer noch dasselbe Problem.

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
docker build -t agentlab-node:phase02 .
agentlab run --runtime docker --repeat 2
```

Bei drei Kontrollen und zwei Wiederholungen sind das sechs Versuche. Pro Versuch starte ich zwei kurzlebige Container.

1. **Lösung erstellen.** Der erste Container bekommt sechs Dateien, die [Aufgabe](tasks/wiki-search/001-alias-fallback/prompt.md) und die ausgewählte Skriptänderung. Bei `noop` bleibt die Datei unverändert. Python liest die Lösungsdatei zurück und speichert bei Änderungen einen Diff.
2. **Lösung ausführen.** Der zweite Container startet wieder mit dem ursprünglichen Stand. Python ersetzt nur die Lösungsdatei und übergibt die Testeingaben. Node führt [zwölf gezielte Fälle](tasks/wiki-search/001-alias-fallback/checks/contract.json) aus und liefert für 298 Suchanfragen die ersten fünf Treffer in ihrer Reihenfolge zurück.

Die Auswertung mache ich in [Python](src/agentlab/grading.py). Die erwarteten Treffer bleiben dort. Ein Detail bei den zwölf Fällen finde ich wichtig. Wenn die Suche schon Treffer hat, prüfe ich auch die übergebene Liste nach dem Aufruf. Eine Funktion kann das richtige Ergebnis zurückgeben und gleichzeitig die ursprüngliche Reihenfolge im Aufrufer kaputtmachen.

Beide Container teilen sich ein Zeitbudget von 30 Sekunden. Jeder bekommt maximal eine CPU, 256 MiB RAM und 64 Prozesse bzw. Threads. Das [Arbeitsverzeichnis](src/agentlab/sandbox.py) liegt in einem 16 MiB großen tmpfs. Das Root-Dateisystem ist schreibgeschützt. Es gibt keinen eingebundenen Projektordner und außer Loopback kein Netzwerk. Bei einem Abbruch versucht der Runner, den betroffenen Container anhand seines eindeutigen Namens zu entfernen. Ein Timeout zählt als Lauffehler.

Ohne `--runtime docker` laufen die bekannten Skripte weiterhin lokal in getrennten temporären Verzeichnissen mit meinen Benutzerrechten. Dort gilt nur das Zeitlimit. Wenn ich Docker ausdrücklich angebe und die Engine oder das Image fehlt, bricht der Start ab.

Die 298 Listen prüfen, ob sich das Verhalten gegenüber der freigegebenen Suche geändert hat. Auch ein bekannter Fehlalarm kann dabei genau der Referenz entsprechen. Die Relevanz der Antworten habe ich im [Suchprojekt](https://github.com/werzingerma/wiki-search/blob/main/results/final.md) separat ausgewertet.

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

Der Exit-Code der CLI ist 0 bei erwarteten Kontrollläufen, 1 bei Abweichungen oder Lauffehlern und 2 bei ungültigen Argumenten, fehlerhafter Konfiguration oder fehlenden Voraussetzungen. [GitHub Actions](.github/workflows/check.yml) führt je zwei Durchgänge lokal und in Docker aus. Die [Docker-Tests](tests/test_docker.py) prüfen auf Linux mit cgroup v2 die wirksamen Limits, die Trennung der Arbeitsverzeichnisse und das Aufräumen nach einem absichtlich ausgelösten Timeout. Nach dem Image-Build kann ich sie in Bash separat starten.

```sh
AGENTLAB_DOCKER_TESTS=1 python -m pytest -q tests/test_docker.py
```

**Bisher laufen nur die drei bekannten Skripte.** Die Testfälle stehen öffentlich im Repository. Eine Lösung könnte sich die Antworten merken. Außerdem läuft der Lösungscode im selben Node-Prozess wie die Abfragen und könnte dessen Ausgabe manipulieren. Für beliebige fremde Patches würde ich diesen Aufbau deshalb noch nicht verwenden.
