import difflib
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from pydantic import Field, model_validator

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


def apply_control(task: Task, agent: Agent, work: Path) -> str:
    target = work / "src/release.js"
    original = target.read_text(encoding="utf-8")
    if agent != Agent.NOOP:
        shutil.copyfile(task.folder / "solutions" / f"{agent.value}.js", target)
    updated = target.read_text(encoding="utf-8")
    return "".join(
        difflib.unified_diff(
            original.splitlines(keepends=True),
            updated.splitlines(keepends=True),
            fromfile="a/src/release.js",
            tofile="b/src/release.js",
        )
    )


def trial(root: Path, task: Task, agent: Agent, attempt: int, output: Path) -> dict:
    key = f"{task.spec.id}-{agent.value}-{attempt:03}"
    start = time.perf_counter()
    record = {
        "task": task.spec.id,
        "commit": task.spec.commit,
        "agent": agent.value,
        "attempt": attempt,
        "patch": None,
        "checks": None,
        "outcome": "error",
        "errors": [],
    }
    try:
        # Temporary copies prevent state leaking between trusted controls.
        # This is not a security boundary. Do not execute arbitrary patches here.
        with tempfile.TemporaryDirectory(dir=root / ".agentlab") as temp:
            work = Path(temp)
            shutil.copytree(task.folder / "fixture", work, dirs_exist_ok=True)
            patch = apply_control(task, agent, work)
            if patch:
                record["patch"] = f"{key}.patch"
                (output / record["patch"]).write_text(patch, encoding="utf-8", newline="\n")
            process = subprocess.run(
                ["node", str(task.folder / "checks/run.mjs")],
                check=False,
                cwd=work,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=task.spec.timeout_seconds,
            )
            if process.returncode:
                raise RuntimeError(
                    f"Node beendet mit {process.returncode}: {process.stderr[:1200]}"
                )
            evaluation = Evaluation.model_validate_json(process.stdout)
            record["checks"] = evaluation.model_dump()
            record["errors"] = differences(task, agent, evaluation)
            solved = all(not group.failures for _, group in evaluation)
            record["outcome"] = "solved" if solved else "failed"
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        record["errors"] = [str(exc)]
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
