"""Build test inputs and compare the worker output outside the sandbox."""

import json
from dataclasses import dataclass
from typing import Any

from .tasks import Task


@dataclass(frozen=True)
class Cases:
    contract: list[dict]
    regression: list[dict]

    @classmethod
    def load(cls, task: Task):
        def read(name):
            rows = json.loads((task.folder / f"checks/{name}.json").read_bytes())
            if len({row["id"] for row in rows}) != len(rows):
                raise ValueError("Doppelte Fall-ID")
            return rows

        contract = read("contract")
        for case in contract:
            if case.get("alias") and not case.get("expected"):
                raise ValueError(f"Fehlende erwartete Treffer für {case['id']}")
        return cls(contract, read("regression"))

    def inputs(self) -> dict:
        return {
            "contract": [
                {
                    "query": row["query"],
                    "profile": row.get("profile", "full"),
                    "before": row.get("before", []),
                    "emptyIndex": row.get("emptyIndex", False),
                }
                for row in self.contract
            ],
            "regression": [row["query"] for row in self.regression],
        }

    def grade(self, actual: Any) -> dict:
        if not isinstance(actual, dict) or set(actual) != {"contract", "regression"}:
            raise ValueError("Ungültige Ergebnisgruppen")
        scores = {}
        for name, cases in (("contract", self.contract), ("regression", self.regression)):
            results = actual[name]
            if not isinstance(results, list) or len(results) != len(cases):
                raise ValueError(f"Unvollständige Antworten für {name}")
            failures = []
            for case, value in zip(cases, results, strict=True):
                if name == "contract":
                    initial = case.get("before", [])
                    expected = {
                        "result": {
                            "ids": case.get("expected", initial),
                            "alternative": case.get("alias"),
                        },
                        "input": initial,
                    }
                else:
                    expected = case["expected"]
                if value != expected:
                    failures.append(
                        {
                            "id": case["id"],
                            "query": case["query"],
                            "expected": expected,
                            "actual": value,
                        }
                    )
            scores[name] = {
                "total": len(cases),
                "passed": len(cases) - len(failures),
                "failures": failures,
            }
        return scores
