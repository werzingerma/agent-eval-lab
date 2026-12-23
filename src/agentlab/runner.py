import difflib
import json
import subprocess
import time
from pathlib import Path
from typing import Any

from pydantic import Field, model_validator

from .grading import Cases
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


def trial(
    backend: Backend, task: Task, source: Snapshot, agent: Agent, attempt: int, output: Path
) -> dict:
    key = f"{task.spec.id}-{agent.value}-{attempt:03}"
    start = time.perf_counter()
    deadline = start + task.spec.timeout_seconds
    record = {
        "task": task.spec.id,
        "commit": task.spec.commit,
        "snapshot": {"source": source.source, "sha256": source.digest},
        "timeout_seconds": task.spec.timeout_seconds,
        "limits": task.spec.limits.model_dump() if backend.runtime == Runtime.DOCKER else None,
        "agent": agent.value,
        "attempt": attempt,
        "patch": None,
        "checks": None,
        "outcome": "error",
        "errors": [],
    }
    stage = "agent"
    try:
        replacement = None
        if agent != Agent.NOOP:
            replacement = (task.folder / "solutions" / f"{agent.value}.js").read_text(
                encoding="utf-8"
            )
        answer = backend.execute(
            {
                "stage": stage,
                "files": source.files,
                "prompt": task.prompt,
                "replacement": replacement,
            },
            task.spec.limits,
            deadline - time.perf_counter(),
        )
        record["node"] = answer["node"]
        updated = answer["result"]
        if not isinstance(updated, str) or len(updated.encode()) > 65536:
            raise ValueError("Ungültige oder zu große Lösungsdatei")
        patch = "".join(
            difflib.unified_diff(
                source.files[TARGET].splitlines(keepends=True),
                updated.splitlines(keepends=True),
                fromfile=f"a/{TARGET}",
                tofile=f"b/{TARGET}",
            )
        )
        if patch:
            record["patch"] = f"{key}.patch"
            (output / record["patch"]).write_text(patch, encoding="utf-8", newline="\n")
        stage = "evaluate"
        cases = Cases.load(task)
        answer = backend.execute(
            {"stage": stage, "files": {**source.files, TARGET: updated}, **cases.inputs()},
            task.spec.limits,
            deadline - time.perf_counter(),
        )
        if answer["node"] != record["node"]:
            raise ValueError("Unterschiedliche Node-Versionen im selben Versuch")
        evaluation = Evaluation.model_validate(cases.grade(answer["result"]))
        if time.perf_counter() > deadline:
            raise TimeoutError("Zeitbudget für den Versuch aufgebraucht")
        record["checks"] = evaluation.model_dump()
        record["errors"] = differences(task, agent, evaluation)
        solved = all(not group.failures for _, group in evaluation)
        record["outcome"] = "solved" if solved else "failed"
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
    return record


def check_runtime(root: Path) -> str:
    node = subprocess.run(
        ["node", "--version"], check=True, capture_output=True, text=True, timeout=10
    ).stdout.strip()
    if tuple(map(int, node.lstrip("v").split("."))) < (22, 15, 0):
        raise ValueError("Node.js ab 22.15 erforderlich.")
    for name in ("minisearch", "@orama/stemmers"):
        if not (root / "node_modules" / name / "package.json").is_file():
            raise ValueError("JS-Abhängigkeiten fehlen. Bitte npm ci --ignore-scripts ausführen.")
    return node


def save_report(output: Path, report: dict) -> None:
    (output / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    lines = [
        "# Agent Evaluation Lab · Kontrolllauf",
        "",
        "Skriptlösungen ohne Modell. Die Kalibrierung prüft auch die erwarteten Fehler.",
        "",
        f"Modus `{report['runtime']}` · Quelle `{report['trials'][0]['snapshot']['source']}`",
        "",
        "| Aufgabe | Agent | Versuch | Verhalten | Suchlisten | Gelöst | Wie erwartet |",
        "| --- | --- | ---: | ---: | ---: | --- | --- |",
    ]
    for row in report["trials"]:
        scores = [f"{v['passed']}/{v['total']}" for v in (row["checks"] or {}).values()]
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
                    "Nein" if row["errors"] else "Ja",
                ]
            )
            + " |"
        )
    has_failures = False
    for row in report["trials"]:
        groups = row["checks"] or {}
        failures = [item for group in groups.values() for item in group["failures"]]
        if not failures and not row["errors"]:
            continue
        if not has_failures:
            lines += ["", "## Fehlgeschlagene Fälle", ""]
            has_failures = True
        lines += [f"### {row['task']} · {row['agent']} · Versuch {row['attempt']}", ""]
        for error in row["errors"]:
            lines += ["```text", error, "```", ""]
        for name, group in groups.items():
            if group["failures"]:
                title = "Verhalten" if name == "contract" else "Suchlisten"
                lines += [f"**{title}**", ""]
                for item in group["failures"]:
                    lines.append(f"- `{item['id']}` · `{item['query']}`")
                lines.append("")
    if not has_failures:
        lines += ["", "Alle Prüfungen bestanden.", ""]
    lines += ["[Erwartete und tatsächliche Treffer je Fehler](report.json)", ""]
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")
