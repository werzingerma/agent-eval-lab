"""Compare a full workshop matrix from local runs or downloaded workflow artifacts."""

import json
from pathlib import Path
from zipfile import ZipFile

from .benchmark import event_usage
from .coding import Strategy
from .runner import Evaluation
from .tasks import WORKSHOP_TARGETS


def reports(source: Path):
    if source.is_dir():
        paths = (
            [source / "report.json"]
            if (source / "report.json").is_file()
            else sorted(source.glob("*/report.json"))
        )
        if not paths:
            raise ValueError(f"Keine Berichte in {source}")
        for path in paths:
            yield json.loads(path.read_bytes()), path.parent
    else:
        from zipfile import Path as ZipPath

        with ZipFile(source) as archive:
            names = [name for name in archive.namelist() if name.endswith("/report.json")]
            if len(names) != 1:
                raise ValueError(f"Genau ein Bericht pro Archiv erwartet: {source}")
            path = ZipPath(archive, names[0])
            yield json.loads(path.read_bytes()), path.parent


def score(row):
    if row is None:
        return None
    if row["outcome"] == "error":
        return {"outcome": "error"}
    if row.get("generation_limit"):
        return {"outcome": "limit"}
    if "candidate_error" in row:
        return {"outcome": "candidate_error"}
    evaluation = Evaluation.model_validate(row["checks"])
    failed = [f"{name}/{case.id}" for name, group in evaluation for case in group.failures]
    if row["outcome"] != ("failed" if failed else "solved"):
        raise ValueError("Ergebnis passt nicht zu den Testwerten")
    return {
        "outcome": row["outcome"],
        "passed": sum(g.passed for _, g in evaluation),
        "failed": failed,
    }


def read_trial(row, folder, model):
    key = row["task"]
    trace = f"{key}-ollama-001.jsonl"
    if key not in WORKSHOP_TARGETS or row["attempt"] != 1 or row["trace"] != trace:
        raise ValueError("Pro Aufgabe wird genau ein Ollama-Versuch erwartet")
    events = [json.loads(line) for line in (folder / trace).read_bytes().splitlines()]
    if (
        not events
        or events[0].get("model") != model
        or events[0].get("strategy") != row["strategy"]
    ):
        raise ValueError(f"Protokoll passt nicht zum Versuch für {key}")
    stats = event_usage(events)
    initial, final = score(row.get("initial")), score(row)
    if final["outcome"] not in ("error", "limit") and (not initial or not stats["drafts"]):
        raise ValueError(f"Erstentwurf für {key} fehlt")
    return {
        "task": key,
        "initial": initial,
        "final": final,
        "elapsed_ms": row["elapsed_ms"],
        **{k: stats[k] for k in ("input_tokens", "output_tokens", "repairs", "previews", "drafts")},
        "issues": [i["kind"] for e in events if e["action"] == "diagnose" for i in e["issues"]],
        "restarts": sum(e["action"] == "restart" for e in events),
        "fallback": any(e.get("fallback") for e in events),
        "errors": row["errors"],
    }


def summarize_trials(trials):
    def solved(row):
        return row["outcome"] == "solved"

    paired = [
        t
        for t in trials
        if t["initial"] and "error" not in (t["initial"]["outcome"], t["final"]["outcome"])
    ]

    def total(key):
        return sum(t[key] for t in trials) if all(t[key] is not None for t in trials) else None

    return {
        "solved": sum(solved(t["final"]) for t in trials),
        "evaluated": sum(t["final"]["outcome"] != "error" for t in trials),
        "errors": sum(bool(t["errors"]) for t in trials),
        "limits": sum(t["final"]["outcome"] == "limit" for t in trials),
        "paired": len(paired),
        "gained": sum(not solved(t["initial"]) and solved(t["final"]) for t in paired),
        "lost": sum(solved(t["initial"]) and not solved(t["final"]) for t in paired),
        "repairs": total("repairs"),
        "input_tokens": total("input_tokens"),
        "output_tokens": total("output_tokens"),
    }


def combine(sources):
    settings = None
    tasks, models, variants = {}, {}, {}
    for source in sources:
        for report, folder in reports(source):
            if (
                report["suite"] != "workshop"
                or report["runtime"] != "docker"
                or not report["model"]
            ):
                raise ValueError("Nur Workshop-Modellversuche in Docker sind vergleichbar")
            model = report["model"]
            name = model["name"]
            if models.setdefault(name, model["digest"]) != model["digest"]:
                raise ValueError(f"Modellversion gewechselt: {name}")
            config = {k: model[k] for k in ("options", "agent_seconds")}
            if settings is not None and settings != config:
                raise ValueError("Unterschiedliche Modelloptionen oder Zeitbudgets")
            settings = config
            rows = report["trials"]
            if len(rows) != len(WORKSHOP_TARGETS) or {r["task"] for r in rows} != set(
                WORKSHOP_TARGETS
            ):
                raise ValueError("Sieben verschiedene Workshop-Aufgaben erwartet")
            strategy = Strategy(rows[0]["strategy"])
            if any(r["strategy"] != strategy for r in rows) or (name, strategy) in variants:
                raise ValueError(f"Doppelte oder gemischte Strategie für {name}")
            trials = []
            for row in rows:
                task = row["task"]
                fingerprint = {
                    k: row[k]
                    for k in (
                        "snapshot",
                        "prompt_sha256",
                        "checks_sha256",
                        "timeout_seconds",
                        "limits",
                    )
                }
                if tasks.setdefault(task, fingerprint) != fingerprint:
                    raise ValueError(f"Aufgabe oder Limits verändert: {task}")
                trials.append(read_trial(row, folder, name))
            variants[name, strategy] = {
                "name": name,
                "strategy": strategy.value,
                "started": report["started"],
                "image": report["image"],
                "node": report["node"],
                "summary": summarize_trials(trials),
                "trials": trials,
            }
    methods = [s for s in Strategy if any(method == s for _, method in variants)]
    if (
        Strategy.DIRECT not in methods
        or len(methods) < 2
        or len(variants) != len(models) * len(methods)
    ):
        raise ValueError("Je Modell sind direct und dieselben weiteren Strategien erforderlich")
    return {
        "settings": settings,
        "models": models,
        "tasks": tasks,
        "variants": [variants[name, s] for name in sorted(models) for s in methods],
    }


def write_comparison(output: Path, data):
    lines = [
        "# Workshop · Strategievergleich",
        "",
        "| Modell | Strategie | Gelöst | Gewonnen | Verloren | Korrekturen | Ausgabetokens | Tokenlimit | Lauffehler |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for variant in data["variants"]:
        s = variant["summary"]
        tokens = s["output_tokens"] if s["output_tokens"] is not None else "–"
        lines.append(
            f"| {variant['name']} | {variant['strategy']} | {s['solved']}/{s['evaluated']} | {s['gained']} | {s['lost']} | {s['repairs']} | {tokens} | {s['limits']} | {s['errors']} |"
        )
    lines += [
        "",
        (
            "Gewonnen und verloren beziehen sich auf den ersten vollständigen Entwurf desselben Versuchs. "
            "Ein erreichtes Tokenlimit zählt als ungelöst. Ohne vollständigen Erstentwurf entfällt der Vorher-Nachher-Vergleich. "
            "Die Tokenzahlen summieren alle Modellantworten einer Variante. Bei fehlenden Angaben steht ein Strich."
        ),
        "",
    ]
    for model in data["models"]:
        variants = [v for v in data["variants"] if v["name"] == model]
        lines += [
            f"## {model}",
            "",
            "| Aufgabe | " + " | ".join(v["strategy"] for v in variants) + " |",
            "| --- |" + " ---: |" * len(variants),
        ]
        for task in data["tasks"]:
            cells = []
            for variant in variants:
                row = next(t for t in variant["trials"] if t["task"] == task)
                first, last = display(row["initial"]), display(row["final"])
                cells.append(
                    last if first == last or row["initial"] is None else f"{first} → {last}"
                )
            lines.append(f"| {task.removeprefix('workshop-')} | " + " | ".join(cells) + " |")
        lines += [
            "",
            "Die Zahlen zeigen bestandene Fälle. Ein Pfeil markiert eine Änderung zwischen Erstentwurf und Abgabe.",
            "",
        ]
    output.mkdir(parents=True, exist_ok=False)
    (output / "comparison.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (output / "comparison.md").write_text("\n".join(lines), encoding="utf-8")


def display(score):
    if not score:
        return "–"
    if "passed" in score:
        text = f"{score['passed']}/{score['passed'] + len(score['failed'])}"
        return f"**{text}**" if score["outcome"] == "solved" else text
    return {"limit": "Tokenlimit", "candidate_error": "Codefehler", "error": "Lauffehler"}[
        score["outcome"]
    ]
