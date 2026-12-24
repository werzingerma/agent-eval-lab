import difflib
import hashlib
import json
import subprocess
import time
from pathlib import Path
from typing import Any

from pydantic import Field, model_validator

from .coding import Strategy, generate
from .grading import Cases
from .ollama import Ollama, TokenLimit
from .sandbox import Backend, Runtime
from .snapshot import TARGET, Snapshot
from .tasks import Agent, Schema, Task


class Failure(Schema):
    id: str
    query: str
    expected: Any
    actual: Any


class Checks(Schema):
    passed: int = Field(ge=0)
    total: int = Field(gt=0)
    failures: list[Failure]

    @model_validator(mode="after")
    def check_counts(self):
        if self.passed + len(self.failures) != self.total:
            raise ValueError("Unvollständige Prüfergebnisse")
        return self


class Evaluation(Schema):
    contract: Checks
    regression: Checks


def differences(task: Task, agent: Agent, evaluation: Evaluation) -> list[str]:
    """Calibration checks the identities of failures, not just their number."""
    expected = task.spec.expected_failures[agent]
    errors = []
    for group, result in evaluation:
        if result.total != getattr(task.spec.totals, group):
            errors.append(f"{group}: unerwartete Anzahl Tests ({result.total})")
        want = sorted(getattr(expected, group))
        found = sorted(f.id for f in result.failures)
        if found != want:
            errors.append(f"{group}: erwartete Fehler {want}, erhalten {found}")
    return errors


def evaluate(backend, task, files, cases, seconds, node):
    answer = backend.execute(
        {"stage": "evaluate", "files": files, **cases.inputs(), **task.worker_options},
        task.spec.limits,
        seconds,
    )
    if node is not None and answer["node"] != node:
        raise ValueError("Unterschiedliche Node-Versionen im selben Versuch")
    result = answer["result"]
    if isinstance(result, dict) and "candidateError" in result:
        return {
            "outcome": "failed",
            "candidate_error": str(result["candidateError"])[:500],
            "checks": None,
        }
    evaluation = Evaluation.model_validate(cases.grade(result))
    if any(group.total != getattr(task.spec.totals, name) for name, group in evaluation):
        raise ValueError("Unvollständige Testsuite")
    solved = all(not group.failures for _, group in evaluation)
    return {"outcome": "solved" if solved else "failed", "checks": evaluation.model_dump()}


def trial(
    backend: Backend,
    task: Task,
    source: Snapshot,
    agent: Agent | Ollama,
    attempt: int,
    output: Path,
    *,
    cases: Cases | None = None,
    strategy: Strategy = Strategy.FEEDBACK,
) -> dict:
    name = agent.value if isinstance(agent, Agent) else "ollama"
    key = f"{task.spec.id}-{name}-{attempt:03}"
    start = time.perf_counter()
    deadline = start + task.spec.timeout_seconds
    record = {
        "task": task.spec.id,
        "category": task.spec.category,
        "difficulty": task.spec.difficulty,
        "commit": task.spec.commit,
        "snapshot": {"source": source.source, "sha256": source.digest},
        "timeout_seconds": task.spec.timeout_seconds,
        "limits": task.spec.limits.model_dump() if backend.runtime == Runtime.DOCKER else None,
        "agent": name,
        "attempt": attempt,
        "patch": None,
        "checks": None,
        "outcome": "error",
        "errors": [],
    }
    stage = "agent"
    first_draft = {}
    edits = None
    try:
        replacement = None
        if isinstance(agent, Ollama):
            if task.workshop:
                cases = cases or Cases.load(task)
                record["prompt_sha256"] = hashlib.sha256(task.prompt.encode()).hexdigest()
                record["checks_sha256"] = hashlib.sha256(
                    json.dumps([cases.contract, cases.regression], sort_keys=True).encode()
                ).hexdigest()
            trace = output / f"{key}.jsonl"
            record["trace"] = trace.name
            record["strategy"] = strategy.value
            replacement = generate(
                agent, backend, task, source, trace, strategy, first_draft=first_draft
            )
            deadline = time.perf_counter() + task.spec.timeout_seconds
        elif task.workshop and agent != Agent.NOOP:
            replacement = {
                path: (task.folder / "solutions" / agent.value / path).read_text(encoding="utf-8")
                for path in task.spec.targets
            }
        elif agent != Agent.NOOP:
            replacement = (task.folder / "solutions" / f"{agent.value}.js").read_text(
                encoding="utf-8"
            )
        answer = backend.execute(
            {
                "stage": stage,
                "files": source.files,
                "prompt": task.prompt,
                "replacement": replacement,
                **task.worker_options,
            },
            task.spec.limits,
            deadline - time.perf_counter(),
        )
        record["node"] = answer["node"]
        edits = answer["result"] if task.workshop else {TARGET: answer["result"]}
        if not isinstance(edits, dict) or set(edits) != set(task.spec.targets):
            raise ValueError("Ungültige Zieldateien")
        if any(
            not isinstance(content, str) or len(content.encode()) > 65536
            for content in edits.values()
        ):
            raise ValueError("Ungültige oder zu große Lösungsdatei")
        patch = "".join(
            line
            for path in task.spec.targets
            for line in difflib.unified_diff(
                source.files[path].splitlines(keepends=True),
                edits[path].splitlines(keepends=True),
                fromfile=f"a/{path}",
                tofile=f"b/{path}",
            )
        )
        if patch:
            record["patch"] = f"{key}.patch"
            (output / record["patch"]).write_text(patch, encoding="utf-8", newline="\n")
        stage = "evaluate"
        if cases is None:
            cases = Cases.load(task)
        result = evaluate(
            backend,
            task,
            {**source.files, **edits},
            cases,
            deadline - time.perf_counter(),
            record["node"],
        )
        if time.perf_counter() > deadline:
            raise TimeoutError("Zeitbudget für den Versuch aufgebraucht")
        if isinstance(agent, Agent):
            record["errors"] = differences(task, agent, Evaluation.model_validate(result["checks"]))
        record.update(result)
    except TokenLimit as exc:
        record["generation_limit"] = str(exc)
        record["outcome"] = "failed"
    except (
        OSError,
        ValueError,
        RuntimeError,
        subprocess.TimeoutExpired,
        KeyError,
        TypeError,
    ) as exc:
        record["errors"] = [f"{stage}: {exc}"]
    record["elapsed_ms"] = round((time.perf_counter() - start) * 1000)
    # Score the initial draft only after the chat is over. Exclude replay time from the trial.
    if first_draft and record["outcome"] != "error":
        if first_draft == edits:
            record["initial"] = {
                k: record[k] for k in ("outcome", "checks", "candidate_error") if k in record
            }
        else:
            try:
                record["initial"] = evaluate(
                    backend,
                    task,
                    first_draft,
                    cases or Cases.load(task),
                    task.spec.timeout_seconds,
                    record.get("node"),
                )
            except (
                OSError,
                ValueError,
                RuntimeError,
                subprocess.TimeoutExpired,
                KeyError,
                TypeError,
            ) as exc:
                record["initial"] = {"outcome": "error", "checks": None, "error": str(exc)}
                record["errors"].append(f"initial: {exc}")
    return record


def check_runtime(root: Path) -> str:
    node = subprocess.run(
        ["node", "--version"], check=True, capture_output=True, text=True, timeout=10
    ).stdout.strip()
    if tuple(map(int, node.lstrip("v").split("."))) < (22, 15, 0):
        raise ValueError("Node.js ab 22.15 erforderlich.")
    for name in ("minisearch", "@orama/stemmers", "acorn"):
        if not (root / "node_modules" / name / "package.json").is_file():
            raise ValueError("JS-Abhängigkeiten fehlen. Bitte npm ci --ignore-scripts ausführen.")
    return node


def save_report(output: Path, report: dict) -> None:
    (output / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    model = report.get("model")
    regression = "Regression" if report.get("suite") == "workshop" else "Suchlisten"
    lines = [
        "# Agent Evaluation Lab · " + ("Modellversuch" if model else "Kontrolllauf"),
        "",
        (
            f"Ollama · `{model['name']}` · `{report['trials'][0]['strategy']}` · {report['solved']}/{len(report['trials'])} gelöst."
            if model
            else "Skriptlösungen ohne Modell. Die Kalibrierung prüft auch die erwarteten Fehler."
        ),
        "",
        f"Modus `{report['runtime']}` · Quelle `{report['trials'][0]['snapshot']['source']}`",
        "",
        f"| Aufgabe | Agent | Versuch | Verhalten | {regression} | Gelöst | "
        + ("Schritte" if model else "Wie erwartet")
        + " |",
        "| --- | --- | ---: | ---: | ---: | --- | --- |",
    ]
    for row in report["trials"]:
        scores = [f"{v['passed']}/{v['total']}" for v in (row["checks"] or {}).values()]
        initial = row.get("initial", {}).get("checks")
        if initial and row["checks"]:
            for index, group in enumerate(("contract", "regression")):
                before = initial[group]["passed"]
                if before != row["checks"][group]["passed"]:
                    scores[index] = f"{before} → {scores[index]}"
        agent = row["agent"]
        if row["patch"]:
            agent = f"[{agent}]({row['patch']})"
        lines.append(
            "| "
            + " | ".join(
                [
                    row["task"],
                    agent,
                    str(row["attempt"]),
                    *(scores or ["–", "–"]),
                    {"solved": "Ja", "failed": "Nein", "error": "Lauffehler"}[row["outcome"]],
                    f"[Protokoll]({row['trace']})"
                    if model
                    else ("Nein" if row["errors"] else "Ja"),
                ]
            )
            + " |"
        )
    if model and report.get("suite") == "workshop":
        lines += [
            "",
            "Pfeile zeigen Änderungen der bestandenen Fälle vom ersten vollständigen Entwurf bis zur Abgabe.",
        ]
    has_failures = False
    for row in report["trials"]:
        groups = row["checks"] or {}
        failures = [item for group in groups.values() for item in group["failures"]]
        if (
            not failures
            and not row["errors"]
            and "candidate_error" not in row
            and "generation_limit" not in row
        ):
            continue
        if not has_failures:
            lines += ["", "## Fehlgeschlagene Fälle", ""]
            has_failures = True
        lines += [f"### {row['task']} · {row['agent']} · Versuch {row['attempt']}", ""]
        if "generation_limit" in row:
            lines += [
                row["generation_limit"] + ". Die unvollständige Fassung wurde nicht ausgeführt.",
                "",
            ]
        if "candidate_error" in row:
            lines += [
                "Der Lösungscode hat einen Fehler ausgelöst. Details stehen in `report.json`.",
                "",
            ]
        for error in row["errors"]:
            lines += ["```text", error, "```", ""]
        for name, group in groups.items():
            if group["failures"]:
                title = "Verhalten" if name == "contract" else regression
                lines += [f"**{title}**", ""]
                for item in group["failures"]:
                    lines.append(f"- `{item['id']}` · `{item['query']}`")
                lines.append("")
    if not has_failures:
        lines += ["", "Alle Prüfungen bestanden.", ""]
    lines += ["[Vollständiger Bericht](report.json)", ""]
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")
