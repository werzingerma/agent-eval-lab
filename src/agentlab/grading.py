"""Build test inputs and compare the worker output outside the sandbox."""

import json
from dataclasses import dataclass
from typing import Any

from .tasks import Task


@dataclass(frozen=True)
class Cases:
    contract: list[dict]
    regression: list[dict]
    workshop: bool = False

    @classmethod
    def load(cls, task: Task):
        def read(name):
            rows = json.loads((task.folder / f"checks/{name}.json").read_bytes())
            if len({row["id"] for row in rows}) != len(rows):
                raise ValueError("Doppelte Fall-ID")
            if task.workshop and (
                len(rows) != getattr(task.spec.totals, name)
                or any(
                    not isinstance(row.get("input"), list) or "expected" not in row for row in rows
                )
            ):
                raise ValueError(f"Unvollständige Fälle für {name}")
            return rows

        contract = read("contract")
        for case in contract:
            if case.get("alias") and not case.get("expected"):
                raise ValueError(f"Fehlende erwartete Treffer für {case['id']}")
        return cls(contract, read("regression"), task.workshop)

    def inputs(self) -> dict:
        if self.workshop:
            return {
                name: [row["input"] for row in rows]
                for name, rows in (("contract", self.contract), ("regression", self.regression))
            }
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
                if name == "contract" and not self.workshop:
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
                if json.dumps(value, sort_keys=True) != json.dumps(expected, sort_keys=True):
                    failures.append(
                        {
                            "id": case["id"],
                            "query": json.dumps(case["input"], ensure_ascii=False)
                            if self.workshop
                            else case["query"],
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
