import platform
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated
from uuid import uuid4
from zipfile import BadZipFile

import typer
import yaml
from rich.console import Console
from rich.table import Table

from .benchmark import compare
from .coding import Strategy
from .edit_report import compare_edits, save_edits
from .edits import load_edits, run_edits
from .feedback import run_lab
from .feedback_report import collect, save_comparison
from .ollama import OPTIONS, Ollama
from .runner import check_runtime, save_report, trial
from .sandbox import Backend, Runtime, resolve_image
from .snapshot import snapshot
from .tasks import Agent, Task, discover
from .workshop import combine, write_comparison

app = typer.Typer(
    no_args_is_help=True, help="Agent Evaluation Lab · Skriptkontrollen und lokale Coding-Modelle"
)
console = Console()


def load_tasks() -> list[Task]:
    try:
        return discover(Path.cwd())
    except (ValueError, OSError, yaml.YAMLError) as exc:
        typer.echo(f"Aufgabenkatalog ungültig: {exc}", err=True)
        raise typer.Exit(2) from exc


@app.command("list")
def list_tasks():
    """Verfügbare Aufgaben anzeigen."""
    for task in load_tasks():
        details = f" · {task.spec.category} · {task.spec.difficulty}" if task.workshop else ""
        typer.echo(f"{task.spec.id}  [{task.spec.suite}{details}]  {task.spec.title}")


@app.command()
def show(task_id: str):
    """Aufgabenbeschreibung und Basis-Commit anzeigen."""
    for task in load_tasks():
        if task.spec.id == task_id:
            typer.echo(
                f"Übung · {', '.join(task.spec.targets)}"
                if task.workshop
                else f"{task.spec.repository} @ {task.spec.commit}"
            )
            typer.echo(task.prompt)
            return
    raise typer.BadParameter(f"Unbekannte Aufgabe: {task_id}")


@app.command("edit-lab")
def edit_lab(
    model: Annotated[str, typer.Option(help="Lokales Ollama-Modell")],
    task: Annotated[str | None, typer.Option(help="Nur diese Funktion reparieren")] = None,
    seconds: Annotated[int, typer.Option(min=1, max=1800)] = 600,
):
    """Fünf Bearbeitungsstrategien mit denselben Dateien in Docker vergleichen."""
    root = Path.cwd()
    output = root / "runs" / ("edits-" + uuid4().hex[:8])
    try:
        catalog, _ = load_edits(root)
        if task is not None and task not in catalog:
            raise ValueError("Erlaubte Funktionen: " + ", ".join(catalog))
        backend = Backend(root, Runtime.DOCKER, resolve_image())
        run_edits(
            backend, Ollama.connect(model, seconds), [task] if task else list(catalog), output
        )
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        RuntimeError,
        subprocess.SubprocessError,
    ) as exc:
        typer.echo(f"Bearbeitungsvergleich fehlgeschlagen: {exc}", err=True)
        raise typer.Exit(2) from exc
    typer.echo(f"Ergebnis: {output / 'edits.json'}")


@app.command("edit-report")
def edit_report(
    sources: Annotated[
        list[Path], typer.Argument(exists=True, help="Laufordner oder Workflow-Archive")
    ],
    output: Annotated[Path | None, typer.Option(help="Neuer Ausgabeordner")] = None,
):
    """Reparaturen und Regressionen pro Bearbeitungsstrategie auswerten."""
    destination = output or Path("runs") / ("edit-report-" + uuid4().hex[:8])
    try:
        save_edits(destination, compare_edits(sources, Path.cwd()))
    except (OSError, ValueError, TypeError, KeyError, BadZipFile) as exc:
        typer.echo(f"Auswertung fehlgeschlagen: {exc}", err=True)
        raise typer.Exit(2) from exc
    typer.echo(f"Vergleich: {destination / 'comparison.md'}")


@app.command("feedback-lab")
def feedback_lab(
    model: Annotated[str, typer.Option(help="Lokales Ollama-Modell")],
    tasks: Annotated[str | None, typer.Option(help="Optional eine Auswahl wie page,format")] = None,
    agent_seconds: Annotated[int, typer.Option(min=1, max=1800)] = 600,
):
    """Fünf Rückmeldungen zum selben Erstentwurf in Docker vergleichen."""
    catalog = {t.spec.id.removeprefix("workshop-"): t for t in load_tasks() if t.workshop}
    names = list(catalog) if tasks is None else [name.strip() for name in tasks.split(",")]
    if not names or len(set(names)) != len(names) or set(names) - catalog.keys():
        raise typer.BadParameter("Unbekannte oder doppelte Aufgabe. Auswahl: " + ", ".join(catalog))
    root = Path.cwd()
    output = root / "runs" / ("feedback-" + uuid4().hex[:8])
    try:
        backend = Backend(root, Runtime.DOCKER, resolve_image())
        service = Ollama.connect(model, agent_seconds)
        run_lab(backend, [catalog[name] for name in names], service, output)
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        RuntimeError,
        subprocess.SubprocessError,
    ) as exc:
        typer.echo(f"Feedback-Vergleich fehlgeschlagen: {exc}", err=True)
        raise typer.Exit(2) from exc
    typer.echo(f"Ergebnis: {output / 'feedback.md'}")


@app.command("feedback-report")
def feedback_report(
    sources: Annotated[
        list[Path], typer.Argument(exists=True, help="Laufordner oder Workflow-Archive")
    ],
    output: Annotated[Path | None, typer.Option(help="Neuer Ausgabeordner")] = None,
):
    """Vollständige Feedback-Läufe prüfen und zusammenfassen."""
    destination = output or Path("runs") / ("feedback-report-" + uuid4().hex[:8])
    try:
        save_comparison(destination, collect(sources, load_tasks()))
    except (OSError, ValueError, TypeError, KeyError, BadZipFile) as exc:
        typer.echo(f"Auswertung fehlgeschlagen: {exc}", err=True)
        raise typer.Exit(2) from exc
    typer.echo(f"Vergleich: {destination / 'comparison.md'}")


@app.command("workshop-report")
def workshop_report(
    sources: Annotated[list[Path], typer.Argument(exists=True, help="ZIP-Archive oder Laufordner")],
    output: Annotated[Path | None, typer.Option(help="Neuer Ausgabeordner")] = None,
):
    """Erstentwürfe und Abgaben der Workshop-Strategien vergleichen."""
    destination = output or Path("runs") / ("workshop-" + uuid4().hex[:8])
    try:
        comparison = combine(sources)
        write_comparison(destination, comparison)
    except (OSError, ValueError, TypeError, KeyError, BadZipFile) as exc:
        typer.echo(f"Auswertung fehlgeschlagen: {exc}", err=True)
        raise typer.Exit(2) from exc
    typer.echo(f"Vergleich: {destination / 'comparison.md'}")


@app.command("compare")
def compare_models(
    model: Annotated[list[str], typer.Option(help="Je Modell einmal --model angeben")],
    strategy: Annotated[
        list[Strategy] | None, typer.Option(help="Strategie auswählen, mehrfach möglich")
    ] = None,
    all_strategies: Annotated[
        bool, typer.Option("--all-strategies", help="Alle Strategien vergleichen")
    ] = False,
    suite: str = "wiki-search",
    repeat: Annotated[int, typer.Option(min=1, max=100)] = 2,
    agent_seconds: Annotated[int, typer.Option(min=1, max=1800)] = 600,
    repo: Annotated[
        Path | None, typer.Option(exists=True, file_okay=False, resolve_path=True)
    ] = None,
):
    """Lokale Modelle und Strategien mit denselben Aufgaben in Docker vergleichen."""
    tasks = [t for t in load_tasks() if t.spec.suite == suite]
    if not tasks:
        raise typer.BadParameter(f"Unbekannte Suite: {suite}", param_hint="--suite")
    if all_strategies and strategy:
        raise typer.BadParameter("--strategy und --all-strategies schließen sich aus.")
    strategies = list(Strategy) if all_strategies else strategy or [Strategy.FEEDBACK]
    if len(set(strategies)) != len(strategies):
        raise typer.BadParameter("Doppelte Strategie. Für Wiederholungen --repeat verwenden.")
    if len(model) * len(strategies) < 2 or len(set(model)) != len(model):
        raise typer.BadParameter(
            "Mindestens zwei verschiedene Modelle oder Strategien erforderlich.",
            param_hint="--model",
        )
    root = Path.cwd()
    name = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    output = root / "runs" / name
    try:
        backend = Backend(root, Runtime.DOCKER, resolve_image())
        models = [Ollama.connect(key, agent_seconds) for key in model]
        data = compare(backend, tasks, models, repeat, output, repo, strategies=strategies)
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        typer.echo(f"Vergleich fehlgeschlagen: {exc}", err=True)
        raise typer.Exit(2) from exc
    for item in data["models"]:
        stats = item["summary"]
        typer.echo(
            f"{item['name']} · {item['strategy']} · {stats['solved']}/{stats['evaluated']} gelöst · {stats['errors']} Lauffehler"
        )
    typer.echo(f"Vergleich: {output.relative_to(root) / 'comparison.md'}")
    if any(item["summary"]["errors"] for item in data["models"]):
        raise typer.Exit(1)


@app.command()
def run(
    suite: str = typer.Option("wiki-search", help="Suite aus dem Aufgabenkatalog"),
    agents: Annotated[
        str | None, typer.Option(help="Kontrollen, standardmäßig noop,partial,reference")
    ] = None,
    model: Annotated[
        str | None, typer.Option(help="Lokales Ollama-Modell, erfordert --runtime docker")
    ] = None,
    strategy: Annotated[Strategy | None, typer.Option(help="Strategie für --model")] = None,
    agent_seconds: Annotated[
        int, typer.Option(min=1, max=1800, help="Zeit für Modell und Beispiel pro Versuch")
    ] = 300,
    repeat: int = typer.Option(1, min=1, max=100, help="Versuche je Aufgabe und Kontrolle"),
    runtime: Annotated[
        Runtime, typer.Option(help="Lokal für bekannte Kontrollen oder in Docker")
    ] = Runtime.LOCAL,
    repo: Annotated[
        Path | None,
        typer.Option(
            "--repo",
            exists=True,
            file_okay=False,
            resolve_path=True,
            help="Snapshot aus dem festgelegten Commit dieses Git-Repos lesen",
        ),
    ] = None,
):
    """Skriptkontrollen kalibrieren oder ein Ollama-Modell bewerten."""
    root = Path.cwd()
    tasks = [t for t in load_tasks() if t.spec.suite == suite]
    if not tasks:
        raise typer.BadParameter(f"Unbekannte Suite: {suite}", param_hint="--suite")
    if model is not None and (agents is not None or runtime != Runtime.DOCKER):
        raise typer.BadParameter("--model erfordert --runtime docker und schließt --agents aus.")
    if model is None and strategy is not None:
        raise typer.BadParameter("--strategy erfordert --model.")
    selected: list[Agent | Ollama]
    try:
        selected = (
            list(Agent) if agents is None else [Agent(key.strip()) for key in agents.split(",")]
        )
    except ValueError as exc:
        raise typer.BadParameter(
            "Erlaubt sind noop, partial und reference.", param_hint="--agents"
        ) from exc
    if len(set(selected)) != len(selected):
        raise typer.BadParameter("Doppelte Kontrolle. Für Wiederholungen --repeat verwenden.")
    start = datetime.now(UTC)
    name = start.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    output = root / "runs" / name
    try:
        sources = [snapshot(task, repo) for task in tasks]
        image = resolve_image() if runtime == Runtime.DOCKER else None
        backend = Backend(root, runtime, image)
        llm = Ollama.connect(model, agent_seconds) if model is not None else None
        if llm:
            selected = [llm]
        if runtime == Runtime.LOCAL:
            check_runtime(root)
            (root / ".agentlab").mkdir(exist_ok=True)
        output.mkdir(parents=True)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        typer.echo(f"Start fehlgeschlagen: {exc}", err=True)
        raise typer.Exit(2) from exc

    trials = []
    table = Table(
        title=f"Agent Evaluation Lab · {llm.name if llm else 'Skriptkontrollen'}",
        box=None,
        padding=(0, 1),
    )
    for title in (
        "Aufgabe",
        "Agent",
        "Nr.",
        "Verhalten",
        "Regression" if suite == "workshop" else "Listen",
        "Gelöst",
        "Dauer" if llm else "Erwartet",
    ):
        table.add_column(title)
    for task, source in zip(tasks, sources, strict=True):
        for attempt in range(1, repeat + 1):
            for agent in selected:
                row = trial(
                    backend,
                    task,
                    source,
                    agent,
                    attempt,
                    output,
                    strategy=strategy or Strategy.FEEDBACK,
                )
                trials.append(row)
                grades = [f"{v['passed']}/{v['total']}" for v in (row["checks"] or {}).values()]
                table.add_row(
                    task.spec.id,
                    row["agent"],
                    str(attempt),
                    *(grades or ["–", "–"]),
                    {"solved": "Ja", "failed": "Nein", "error": "Fehler"}[row["outcome"]],
                    f"{row['elapsed_ms'] / 1000:.1f}s"
                    if llm
                    else ("Nein" if row["errors"] else "Ja"),
                )
                for error in row["errors"]:
                    typer.echo(f"{task.spec.id}/{row['agent']}/{attempt}: {error}", err=True)
    ok = not any(row["errors"] for row in trials)
    save_report(
        output,
        {
            "schema": 3,
            "model": {
                "name": llm.name,
                "digest": llm.digest,
                "options": OPTIONS,
                "agent_seconds": llm.seconds,
            }
            if llm
            else None,
            "runtime": runtime.value,
            "image": image,
            "suite": suite,
            "started": start.isoformat(),
            "python": platform.python_version(),
            "node": next((row["node"] for row in trials if "node" in row), None),
            "calibrated": None if llm else ok,
            "solved": sum(row["outcome"] == "solved" for row in trials),
            "trials": trials,
        },
    )
    console.print(table)
    typer.echo(f"Bericht: {output.relative_to(root) / 'report.md'}")
    if not ok:
        raise typer.Exit(1)
    if llm:
        solved = sum(row["outcome"] == "solved" for row in trials)
        typer.echo(f"{solved}/{len(trials)} Modellversuche gelöst.")
    else:
        typer.echo("Alle Kontrollläufe entsprechen den Erwartungen.")
