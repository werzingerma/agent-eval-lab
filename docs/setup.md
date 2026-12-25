# Einen Versuch starten

Ich fange mit drei bekannten Lösungen für die [Wiki-Suche](../experiments/wiki-search/README.md) an. So sehe ich direkt, ob der Test überhaupt auf den Fehler reagiert. Dafür brauche ich weder Docker noch einen Modellserver.

## Lokal ausprobieren

Ich verwende Python 3.13 und Node.js 22.15. Erforderlich sind Python ab 3.12 und für den lokalen Modus Node.js ab 22.15 mit npm. Im [Docker-Modus](architecture.md) bringt das Image Node und die Pakete mit. Dort kann ich die npm-Befehle unten überspringen. Alle Befehle laufen im Stammverzeichnis des geklonten Repositories. Für die Installation und den ersten Image-Build brauche ich Internetzugriff.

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

Jeder Aufruf von `run` bekommt einen Ordner unter `runs/`. Im [Markdown-Bericht](../src/agentlab/runner.py) sehe ich die betroffenen Anfragen. In `report.json` stehen zusätzlich die erwarteten und tatsächlichen Ergebnisse, die Laufzeit und die Versionen von Python und Node. Für geänderte Dateien gibt es je Versuch einen Patch. Die Berichte bleiben lokal.

Bei `noop` erwarte ich 6 von 12 gezielten Fällen, bei `partial` 7 und bei `reference` alle 12. Steht in allen drei Zeilen unter **Erwartet** ein Ja, passt der Aufbau. Mit `agentlab run --suite workshop` prüfe ich anschließend die sieben kleineren Aufgaben.

## Mit einem lokalen Modell

Für generierten Code verwende ich [Docker mit Linux-Containern](architecture.md). Ich aktiviere die virtuelle Umgebung im Projektordner. In PowerShell geht das mit `.\.venv\Scripts\Activate.ps1`, in Bash mit `source .venv/bin/activate`. Zuerst prüfe ich, ob dieselben drei Lösungen auch im Container funktionieren.

```sh
docker build -t agentlab-node:local .
agentlab run --runtime docker --repeat 2
```

Danach starte ich Ollama auf `127.0.0.1:11434` und lade [Qwen2.5-Coder 3B](https://ollama.com/library/qwen2.5-coder:3b). Für den Versuch auf der CPU gebe ich dem Modell bis zu zehn Minuten Zeit.

```sh
ollama pull qwen2.5-coder:3b
agentlab run --runtime docker --model qwen2.5-coder:3b --agent-seconds 600
```

Alternativ kann ich auf GitHub unter [Ollama experiment](https://github.com/werzingerma/agent-eval-lab/actions/workflows/model.yml) auf **Run workflow** klicken. Dort läuft Ollama auf dem Linux-Runner. Das Modell wird nur für diesen Versuch heruntergeladen. Die normalen Tests bei einem Push verwenden feste Antworten, damit sie auch dann laufen, wenn der Modellserver ausfällt.

## Die Versuche wiederholen

Die Befehle stehen beim jeweiligen Bericht. Ich führe sie im Hauptverzeichnis des Projekts aus.

- Wiki-Suche mit [einem Modell](../experiments/wiki-search/README.md#selbst-ausprobieren), [drei Modellen](../experiments/models/README.md#selbst-ausprobieren), [mehreren Anläufen](../experiments/retries/README.md#selbst-ausprobieren) oder [Importprüfung](../experiments/tools/README.md#selbst-ausprobieren)
- [Sieben kleinere Aufgaben](../experiments/workshop/README.md#selbst-ausprobieren), [Korrekturstrategien](../experiments/strategies/README.md#selbst-ausprobieren) und [fünf Arten von Feedback](../experiments/feedback/README.md#selbst-ausprobieren)
- [Ganze Dateien, Funktionen und Diffs](../experiments/edit-scope/README.md#selbst-ausprobieren)

## Tests und Grenzen

```sh
python -m pytest -q
ruff check src scripts tests
ruff format --check src scripts tests
```

Der Exit-Code der CLI ist 0 bei erwarteten Kontrollläufen oder ausgewerteten Modellversuchen, 1 bei Abweichungen der Kontrollen oder Lauffehlern und 2 bei ungültigen Argumenten, fehlerhafter Konfiguration oder fehlenden Voraussetzungen. [GitHub Actions](../.github/workflows/check.yml) führt je zwei Durchgänge lokal und in Docker aus. Die [Docker-Tests](../tests/test_docker.py) prüfen auf Linux mit cgroup v2 die wirksamen Limits, die Trennung der Arbeitsverzeichnisse und das Aufräumen nach einem absichtlich ausgelösten Timeout. Nach dem Image-Build kann ich sie in Bash separat starten.

```sh
AGENTLAB_DOCKER_TESTS=1 python -m pytest -q tests/test_docker.py
```

Die Testfälle stehen öffentlich im Repository. Eine Lösung könnte sich die Antworten merken. Außerdem läuft der Lösungscode im selben Node-Prozess wie die Abfragen und könnte dessen Ausgabe manipulieren. Für beliebige fremde Patches würde ich diesen Aufbau deshalb noch nicht verwenden.

[Zurück zum Projekt](../README.md)
