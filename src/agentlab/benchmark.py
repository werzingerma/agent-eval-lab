"""Paired model trials with one frozen task, prompt and set of checks per task ID."""

import hashlib
import json
import platform
from collections import Counter
from datetime import UTC, datetime
from itertools import product
from pathlib import Path
from statistics import median

import typer

from .coding import Strategy
from .grading import Cases
from .ollama import OPTIONS, Ollama
from .runner import save_report, trial
from .sandbox import Backend, Runtime
from .snapshot import snapshot
from .tasks import Task


def usage(trace: Path) -> dict:
    events = (
        [json.loads(line) for line in trace.read_bytes().splitlines()] if trace.exists() else []
    )
    return event_usage(events)


def event_usage(events: list[dict]) -> dict:
    replies = [e for e in events if e["action"] == "response"]
    requests = sum(e["action"] == "request" for e in events)

    def tokens(key):
        counts = [e.get(key) for e in replies]
        if (
            not counts
            or len(counts) != requests
            or any(type(n) is not int or n < 0 for n in counts)
        ):
            return None
        return sum(counts)

    writes = sum(e["action"] == "write_file" for e in events)
    return {
        "input_tokens": tokens("prompt_eval_count"),
        "output_tokens": tokens("eval_count"),
        "repairs": max(0, writes - 1),
        "tool_events": [
            e
            for e in events
            if e["action"] in {"diagnose", "duplicate", "restart", "stop", "submit"}
        ],
        "previews": [e["passed"] for e in events if e["action"] == "preview"],
        "drafts": [e["sha256"] for e in events if e["action"] == "write_file"],
        "files": next((e["paths"] for e in events if e["action"] == "read_files"), []),
    }


def summarize(rows: list[dict]) -> dict:
    measured = [r for r in rows if r["outcome"] != "error"]
    solved = sum(r["outcome"] == "solved" for r in measured)
    failures = Counter()
    for row in measured:
        if "generation_limit" in row:
            failures["Tokenlimit"] += 1
        if "candidate_error" in row:
            kind = row["candidate_error"].partition(":")[0]
            if kind not in {"SyntaxError", "TypeError", "ReferenceError", "RangeError"}:
                kind = "Error"
            failures[kind] += 1
        for group, result in (row["checks"] or {}).items():
            for case in result["failures"]:
                failures[f"{row['task']}/{group}/{case['id']}"] += 1

    def typical(key):
        values = [r[key] for r in measured]
        return median(values) if values and None not in values else None

    return {
        "attempts": len(rows),
        "evaluated": len(measured),
        "scored": sum(r["checks"] is not None for r in measured),
        "errors": len(rows) - len(measured),
        "solved": solved,
        "solve_rate": solved / len(measured) if measured else None,
        "median_ms": typical("elapsed_ms"),
        "median_input_tokens": typical("input_tokens"),
        "median_output_tokens": typical("output_tokens"),
        "repairs": sum(r["repairs"] for r in measured),
        "failures": dict(failures.most_common()),
    }


def draft_pattern(drafts: list[str]) -> str:
    """Assign the same letter to byte-identical submissions within one trial."""
    labels = {digest: chr(ord("A") + i) for i, digest in enumerate(dict.fromkeys(drafts))}
    return " → ".join(labels[digest] for digest in drafts)


def markdown(data: dict) -> str:
    lines = [
        "# Vergleich der Modelle und Strategien",
        "",
        f"Suite `{data['suite']}` · {data['completed']} von {data['planned']} Versuchen beendet.",
        "",
        "| Modell | Strategie | Gelöst | Testwerte | Lauffehler | Dauer | Eingabe | Ausgabe | Korrekturen |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    details = []
    for model in data["models"]:
        info = model["summary"]
        n = info["evaluated"]
        score = f"{info['solved']}/{n}" if n else "–"
        duration = f"{info['median_ms'] / 1000:.1f} s" if n else "–"
        inputs, outputs = [
            info[k] if info[k] is not None else "–"
            for k in ("median_input_tokens", "median_output_tokens")
        ]
        name = model["name"]
        strategy = model["strategy"]
        lines.append(
            f"| `{name}` | {strategy} | {score} | {info['scored']} | {info['errors']} | {duration} | {inputs} | {outputs} | {info['repairs']} |"
        )
        details += [f"### {name} · {strategy}", ""]
        for row in model["trials"]:
            events = row["tool_events"]
            if row["strategy"] == "tools":
                restarts = sum(e["action"] == "restart" for e in events)
                duplicates = sum(e["action"] == "duplicate" for e in events)
                details.append(
                    f"- Versuch {row['attempt']} · {duplicates} Wiederholungen · {restarts} Neustarts"
                )
                if any(e.get("fallback") for e in events):
                    details.append("- Die letzte statisch gültige Fassung wurde abgegeben.")
            if len(row["drafts"]) > 1:
                pattern = draft_pattern(row["drafts"])
                details.append(
                    f"- Entwürfe für `{row['task']}`, Versuch {row['attempt']} · {pattern}"
                )
        for kind, count in list(info["failures"].items())[:5]:
            details.append(f"- {count} × `{kind}`")
        if info["attempts"]:
            details += ["", f"[Versuche und Patches]({model['folder']}/report.md)", ""]
    lines += [
        "",
        (
            "Dauer und Tokenzahlen sind Mediane pro ausgewertetem Versuch. "
            "Die Spalte Testwerte zählt Versuche mit vollständigen Ergebnissen beider Testgruppen. "
            "Jeder weitere Entwurf nach dem ersten zählt als Korrektur. "
            "Gleiche Buchstaben markieren identische Entwürfe innerhalb eines Versuchs. "
            "Lauffehler stehen separat. Ein Fehler im abgegebenen Code zählt als ungelöst."
        ),
        "",
        "## Häufigste Fehler und Einzelberichte",
        "",
        *details,
    ]
    return "\n".join(lines) + "\n"


def compare(
    backend: Backend,
    tasks: list[Task],
    models: list[Ollama],
    repeat: int,
    output: Path,
    repo: Path | None,
    *,
    strategies: list[Strategy] | None = None,
):
    if backend.runtime != Runtime.DOCKER or not backend.image:
        raise ValueError("Der Modellvergleich erfordert Docker.")
    if strategies is None:
        strategies = [Strategy.FEEDBACK]
    if len({model.digest for model in models}) != len(models) or len(set(strategies)) != len(
        strategies
    ):
        raise ValueError("Doppelte Modelle oder Strategien im Vergleich.")
    variants = list(product(strategies, models))
    if len(variants) < 2:
        raise ValueError("Mindestens zwei Varianten erforderlich.")
    prepared = [(task, snapshot(task, repo), Cases.load(task)) for task in tasks]
    started = datetime.now(UTC).isoformat()
    common = {
        "suite": tasks[0].spec.suite,
        "started": started,
        "runtime": "docker",
        "image": backend.image,
        "python": platform.python_version(),
    }
    data = {
        **common,
        "schema": 2,
        "repeat": repeat,
        "completed": 0,
        "planned": len(tasks) * repeat * len(variants),
        "models": [],
        "tasks": [],
        "order": [],
    }
    for task, source, cases in prepared:
        data["tasks"].append(
            {
                "id": task.spec.id,
                "snapshot": source.digest,
                "prompt_sha256": hashlib.sha256(task.prompt.encode()).hexdigest(),
                "checks_sha256": hashlib.sha256(
                    json.dumps([cases.contract, cases.regression], sort_keys=True).encode()
                ).hexdigest(),
            }
        )
    output.mkdir(parents=True)
    for i, (strategy, model) in enumerate(variants, 1):
        folder = f"model-{i:02}"
        (output / folder).mkdir()
        data["models"].append(
            {
                "name": model.name,
                "strategy": strategy.value,
                "max_repairs": strategy.repairs,
                "digest": model.digest,
                "folder": folder,
                "agent_seconds": model.seconds,
                "options": OPTIONS,
                "summary": summarize([]),
                "trials": [],
            }
        )

    for task, source, cases in prepared:
        for attempt in range(1, repeat + 1):
            for (strategy, model), item in zip(variants, data["models"], strict=True):
                directory = output / item["folder"]
                typer.echo(
                    f"{task.spec.id} · {attempt}/{repeat} · {model.name} · {strategy}", color=False
                )
                row = trial(
                    backend, task, source, model, attempt, directory, cases=cases, strategy=strategy
                )
                row.update(usage(directory / row["trace"]))
                item["trials"].append(row)
                item["summary"] = summarize(item["trials"])
                data["order"].append([task.spec.id, attempt, model.name, strategy.value])
                data["completed"] += 1
                save_report(
                    directory,
                    {
                        **common,
                        "schema": 3,
                        "calibrated": None,
                        "model": {
                            k: item[k] for k in ("name", "digest", "agent_seconds", "options")
                        },
                        "node": row.get("node"),
                        "trials": item["trials"],
                        "solved": item["summary"]["solved"],
                    },
                )
                # Keep partial results readable if a subsequent model times out.
                (output / "comparison.json").write_text(
                    json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
                (output / "comparison.md").write_text(markdown(data), encoding="utf-8")
                typer.echo(f"  {row['outcome']} · {row['elapsed_ms'] / 1000:.1f} s")
    return data
