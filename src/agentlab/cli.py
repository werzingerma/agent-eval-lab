import platform
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import typer
import yaml
from rich.console import Console
from rich.table import Table

from .runner import check_runtime, save_report, trial
from .tasks import Agent, Task, discover

app = typer.Typer(
    no_args_is_help=True, help="Agent Evaluation Lab · Lokale Kontrollläufe ohne Modell"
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
        typer.echo(f"{task.spec.id}  [{task.spec.suite}]  {task.spec.title}")


@app.command()
def show(task_id: str):
    """Aufgabenbeschreibung und Basis-Commit anzeigen."""
    for task in load_tasks():
        if task.spec.id == task_id:
            typer.echo(f"{task.spec.repository} @ {task.spec.commit}")
            typer.echo(task.prompt)
            return
    raise typer.BadParameter(f"Unbekannte Aufgabe: {task_id}")


@app.command()
def run(
    suite: str = typer.Option("wiki-search", help="Suite aus dem Aufgabenkatalog"),
    agents: str = typer.Option("noop,partial,reference", help="Kontrollen, durch Kommas getrennt"),
    repeat: int = typer.Option(1, min=1, max=100, help="Versuche je Aufgabe und Kontrolle"),
):
    """Kontrollen ausführen und die erwarteten Fehler je Fall abgleichen."""
    root = Path.cwd()
    tasks = [t for t in load_tasks() if t.spec.suite == suite]
    if not tasks:
        raise typer.BadParameter(f"Unbekannte Suite: {suite}", param_hint="--suite")
    try:
        selected = [Agent(key.strip()) for key in agents.split(",")]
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
        node = check_runtime(root)
        (root / ".agentlab").mkdir(exist_ok=True)
        output.mkdir(parents=True)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        typer.echo(f"Start fehlgeschlagen: {exc}", err=True)
        raise typer.Exit(2) from exc

    trials = []
    table = Table(title="Agent Evaluation Lab · Skriptkontrollen", box=None, padding=(0, 1))
    for title in ("Aufgabe", "Agent", "Nr.", "Verhalten", "Listen", "Gelöst", "Erwartet"):
        table.add_column(title)
    for task in tasks:
        for attempt in range(1, repeat + 1):
            for agent in selected:
                row = trial(root, task, agent, attempt, output)
                trials.append(row)
                grades = [f"{v['passed']}/{v['total']}" for v in (row["checks"] or {}).values()]
                table.add_row(
                    task.spec.id,
                    agent.value,
                    str(attempt),
                    *(grades or ["–", "–"]),
                    {"solved": "Ja", "failed": "Nein", "error": "Fehler"}[row["outcome"]],
                    "Nein" if row["errors"] else "Ja",
                )
                for error in row["errors"]:
                    typer.echo(f"{task.spec.id}/{agent.value}/{attempt}: {error}", err=True)
    ok = not any(row["errors"] for row in trials)
    save_report(
        output,
        {
            "schema": 1,
            "suite": suite,
            "started": start.isoformat(),
            "python": platform.python_version(),
            "node": node,
            "calibrated": ok,
            "trials": trials,
        },
    )
    console.print(table)
    typer.echo(f"Bericht: {output.relative_to(root) / 'report.md'}")
    if not ok:
        raise typer.Exit(1)
    typer.echo("Alle Kontrollläufe entsprechen den Erwartungen.")
