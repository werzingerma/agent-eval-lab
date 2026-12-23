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

Ich verwende Python 3.13 und Node.js 22.15. Erforderlich sind Python ab 3.12 und Node.js ab 22.15 mit npm. Alle Befehle laufen im Stammverzeichnis des geklonten Repositories. Die Installation benötigt Internetzugriff. Danach funktionieren die Kontrollläufe offline.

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

## Was während eines Versuchs passiert

1. Die CLI lädt die [Aufgabenbeschreibung](tasks/wiki-search/001-alias-fallback/prompt.md) über `show`. Für den Lauf liest sie die Konfiguration aus YAML. Pydantic prüft die Felder und die erwarteten Fehler.
2. Der Runner kopiert den vorbereiteten Stand für jeden Versuch in ein neues temporäres Verzeichnis. Die ausgewählte Kontrolle ändert dort höchstens eine Datei.
3. Node führt [zwölf gezielte Fälle](tasks/wiki-search/001-alias-fallback/checks/contract.json) aus. Darunter sind eine bereits gefüllte Liste, die Begrenzung auf drei Vorschläge und ein leeres Wörterbuchziel. Anschließend prüft das Skript für 298 Eingaben die ersten fünf Treffer der Vollsuche ohne Modell, einschließlich ihrer Reihenfolge.
4. Python vergleicht die Fehler-IDs mit der Erwartung. Ein abgebrochener Prozess, ein Timeout oder ein unlesbares Ergebnis gilt als Lauffehler. Die Arbeitskopie wird anschließend entfernt.

Die 298 Listen prüfen, ob sich das Verhalten gegenüber der freigegebenen Suche geändert hat. Auch ein bekannter Fehlalarm kann dabei genau der Referenz entsprechen. Die Relevanz der Antworten habe ich im [Suchprojekt](https://github.com/werzingerma/wiki-search/blob/main/results/final.md) separat ausgewertet.

## Woher der Code kommt

Der [Ausschnitt aus Phase 09](https://github.com/werzingerma/wiki-search/tree/a14679399d091b5d96b7a030923a729b9dffc5d4) enthält die Wortsuche, 113 Dokumente und das Wörterbuch. Für die Aufgabe habe ich eine leere Implementierung von `completeEmpty` als Schnittstelle ergänzt. Die Lösung und die erwarteten Listen stammen aus [Phase 10](https://github.com/werzingerma/wiki-search/tree/5bb3358e6599de08a3837704cd2963ac130009a1). Ein zweiter Checkout wird nur benötigt, wenn ich die Herkunft der Dateien prüfen möchte.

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

Der Exit-Code der CLI ist 0 bei erwarteten Kontrollläufen, 1 bei Abweichungen oder Lauffehlern und 2 bei ungültigen Argumenten, fehlerhafter Konfiguration oder fehlenden Voraussetzungen. GitHub Actions führt die Tests und zwei Durchgänge pro Kontrolle aus.

**Die Prüfungen sind offen und der Code läuft lokal mit den Rechten des aufrufenden Nutzers.** Die temporären Kopien trennen die Versuche voneinander. Für fremde Patches und echte Agenten fehlt noch die Sandbox. Die drei Kontrollen sind deterministisch. Wiederholungen prüfen hier vor allem, ob ein Versuch den nächsten beeinflusst.
