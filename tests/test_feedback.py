import json
from pathlib import Path
from zipfile import ZipFile

import pytest
from typer.testing import CliRunner

from agentlab.cli import app
from agentlab.feedback import Feedback, inspect_draft, public_cases, run_lab
from agentlab.feedback_report import collect, save_comparison, summarize
from agentlab.grading import Cases
from agentlab.ollama import Ollama, TokenLimit
from agentlab.sandbox import Backend, Runtime
from agentlab.tasks import discover

ROOT = Path(__file__).resolve().parents[1]
TASKS = {t.spec.id: t for t in discover(ROOT) if t.workshop}


@pytest.mark.parametrize("task", TASKS.values(), ids=TASKS.keys())
def test_public_cases_only_and_reference(tmp_path, task):
    cases = Cases.load(task)
    probes = public_cases(task, cases)
    assert len(probes) == 3
    assert probes[0][0] == cases.contract[0]["input"]
    assert len({json.dumps(p[0]) for p in probes}) == 3
    assert all(p[0] != c["input"] for p in probes for c in cases.contract[1:] + cases.regression)
    files = {
        p: (task.folder / "solutions/reference" / p).read_text(encoding="utf-8")
        for p in task.spec.targets
    }
    (tmp_path / ".agentlab").mkdir()
    results, issues = inspect_draft(Backend(tmp_path, Runtime.LOCAL), task, files, probes)
    assert not issues and all(r["passed"] for r in results), results


@pytest.mark.parametrize("kind", ["revise", "pass", "initial_limit", "repair_limit"])
def test_shared_prefix_and_delayed_grading(tmp_path, monkeypatch, kind):
    task = TASKS["workshop-page"]
    calls = []
    graded = []

    def chat(self, messages, schema, timeout):
        assert not graded and 0 < timeout <= 60 and schema is None
        calls.append(list(messages))
        assert "[7, 7]" not in str(messages) and "1001" not in str(messages)
        if (kind == "initial_limit" and len(calls) == 1) or (
            kind == "repair_limit" and len(calls) == 2
        ):
            raise TokenLimit({"prompt_eval_count": 20, "eval_count": 1536})
        text = "correct" if kind == "pass" or len(calls) > 1 else "initial"
        return {"content": text}, {"prompt_eval_count": 20, "eval_count": 10}

    def execute(self, payload, limits, seconds):
        assert self.runtime == Runtime.DOCKER
        if payload["stage"] == "diagnose":
            return {"result": {"issues": []}}
        if not payload["regression"]:
            assert len(calls) == 1 and len(payload["contract"]) == 1
            total, size = payload["contract"][0]
            value = (total + size - 1) // size if kind == "pass" else 3
            return {"result": {"contract": [value], "regression": []}}
        graded.append(payload["files"]["src/page.js"])
        actual = {k: [(t + s - 1) // s for t, s in payload[k]] for k in ("contract", "regression")}
        if graded[-1] == "initial\n":
            actual["contract"][0] = 3
        return {"node": "v22", "result": actual}

    monkeypatch.setattr(Backend, "execute", execute)
    monkeypatch.setattr(Ollama, "chat", chat)
    data = run_lab(
        Backend(tmp_path, Runtime.DOCKER, "image"),
        [task],
        Ollama("local:3b", "a" * 64, 60),
        tmp_path / "run",
    )
    row = data["tasks"][0]
    if kind == "initial_limit":
        assert row["status"] == "limit" and not row["branches"] and not graded
        return
    if kind == "pass":
        assert row["status"] == "pass" and len(calls) == len(graded) == 1
        return
    assert graded == ["initial\n", "correct\n"]
    assert len(calls) == 6 and all(c[:-1] == calls[1][:-1] for c in calls[1:])
    assert set(row["branches"]) == set(Feedback)
    assert len({c[-1]["content"] for c in calls[1:]}) == 5
    assert "expected" not in calls[1][-1]["content"]
    assert "expected 2, got 3" in calls[2][-1]["content"]
    assert "Requirement" in calls[3][-1]["content"]
    assert calls[4][-1]["content"].count("Input") == 3
    assert "Numeric result" in calls[5][-1]["content"]
    assert row["initial"]["score"]["outcome"] == "failed"
    assert row["branches"]["diagnosis"]["score"]["outcome"] == "solved"
    if kind == "repair_limit":
        assert row["branches"]["basic"]["score"]["outcome"] == "limit"

    root = tmp_path / "run"
    archive = tmp_path / "run.zip"
    with ZipFile(archive, "w") as z:
        for file in root.rglob("*"):
            if file.is_file():
                z.write(file, file.relative_to(tmp_path))
    combined = collect([archive], [task])
    assert combined == collect([root], [task])
    assert combined["summary"]["methods"]["values"]["gained"] == 1
    assert combined["summary"]["methods"]["values"]["hidden_fixed"] == 0
    assert combined["summary"]["comparable"] == int(kind == "revise")
    save_comparison(tmp_path / "report", combined)
    assert (tmp_path / "report/comparison.md").exists()
    with pytest.raises(ValueError, match="doppelte"):
        collect([archive, root], [task])
    with pytest.raises(ValueError, match="gesamte"):
        collect([root], list(TASKS.values()))
    (root / task.spec.id / (row["initial"]["draft"] + ".json")).write_text("{}")
    with pytest.raises(ValueError, match="Prüfsumme"):
        collect([root], [task])


def test_hidden_changes_exclude_the_prompt_case_and_unscored_pairs():
    def submission(failures):
        return {
            "draft": "draft",
            "input_tokens": 10,
            "output_tokens": 5,
            "score": {"outcome": "failed", "passed": 2, "failed": failures},
        }

    row = {
        "task": "page",
        "status": "revise",
        "initial": submission(["contract/full", "contract/unit"]),
        "branches": {m: submission(["regression/partial", "regression/single"]) for m in Feedback},
    }
    other = json.loads(json.dumps(row))
    other["branches"]["diagnosis"]["score"] = {"outcome": "candidate_error"}
    summary = summarize([row, other], {"page": "contract/full"})
    assert summary["comparable"] == 1
    assert all(
        m["hidden_fixed"] == 1 and m["hidden_broken"] == 2 for m in summary["methods"].values()
    )


def test_invalid_task_selection():
    for tasks in ("page,page", "wiki", ""):
        result = CliRunner().invoke(app, ["feedback-lab", "--model", "test", "--tasks", tasks])
        assert result.exit_code == 2
