from dataclasses import dataclass
from enum import StrEnum
from functools import cached_property
from pathlib import Path
from typing import Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Agent(StrEnum):
    NOOP = "noop"
    PARTIAL = "partial"
    REFERENCE = "reference"


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Totals(Schema):
    contract: int = Field(gt=0)
    regression: int = Field(gt=0)


class Failures(Schema):
    contract: list[str]
    regression: list[str]


class Limits(Schema):
    cpus: float = Field(ge=0.1, le=4)
    memory_mb: int = Field(ge=128, le=2048)
    pids: int = Field(ge=16, le=256)


WORKSHOP_TARGETS = {
    **{
        f"workshop-{name}": [f"src/{name}.js"]
        for name in ("page", "merge", "tags", "format", "tests", "lookup")
    },
    "workshop-filters": ["src/encode.js", "src/decode.js"],
}


class TaskSpec(Schema):
    version: Literal[1, 2]
    id: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    title: str = Field(min_length=1)
    suite: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    category: str = Field(min_length=1)
    repository: str = Field(pattern=r"^[\w.-]+/[\w.-]+$")
    commit: str | None = Field(pattern=r"^[0-9a-f]{40}$")
    evaluator: Literal["wiki-alias-v1", "workshop-v1"]
    difficulty: Literal["easy", "medium", "hard"] | None = None
    targets: list[str] = ["src/release.js"]
    timeout_seconds: int = Field(ge=1, le=300)
    limits: Limits
    totals: Totals
    expected_failures: dict[str, Failures]

    @model_validator(mode="after")
    def check_controls(self) -> Self:
        if self.evaluator == "workshop-v1":
            if (
                self.version != 2
                or self.suite != "workshop"
                or self.commit is not None
                or not self.difficulty
                or self.targets != WORKSHOP_TARGETS.get(self.id)
            ):
                raise ValueError("Ungültige Übung oder Zieldateien")
        elif (
            self.version != 1
            or self.commit is None
            or self.targets != ["src/release.js"]
            or self.suite == "workshop"
        ):
            raise ValueError("Ungültige Wiki-Aufgabe")
        if set(self.expected_failures) != set(Agent):
            raise ValueError("Alle drei Kontrollläufe müssen definiert sein.")
        for agent, groups in self.expected_failures.items():
            for group, ids in groups:
                if len(ids) != len(set(ids)) or len(ids) > getattr(self.totals, group):
                    raise ValueError(f"Unplausible Fehlerliste für {agent}/{group}")
                if agent == Agent.REFERENCE and ids:
                    raise ValueError("Die Referenz muss alle Prüfungen bestehen.")
        return self


@dataclass(frozen=True)
class Task:
    folder: Path
    spec: TaskSpec

    @property
    def workshop(self) -> bool:
        return self.spec.evaluator == "workshop-v1"

    @property
    def worker_options(self) -> dict:
        return {"exercise": self.spec.id.removeprefix("workshop-")} if self.workshop else {}

    @cached_property
    def prompt(self) -> str:
        return (self.folder / "prompt.md").read_text(encoding="utf-8")


def discover(root: Path) -> list[Task]:
    tasks: dict[str, Task] = {}
    for path in sorted((root / "tasks").glob("*/*/task.yaml")):
        spec = TaskSpec.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        if spec.id in tasks or path.parent.parent.name != spec.suite:
            raise ValueError(f"Doppelte ID oder falsche Suite in {path}")
        tasks[spec.id] = Task(path.parent, spec)
    if not tasks:
        raise ValueError("Keine Aufgaben gefunden. Bitte im Projektverzeichnis ausführen.")
    return list(tasks.values())
