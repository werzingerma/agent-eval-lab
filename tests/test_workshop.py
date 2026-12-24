import json
from pathlib import Path

import pytest

from agentlab.benchmark import summarize, usage
from agentlab.coding import Strategy, generate
from agentlab.grading import Cases
from agentlab.ollama import Ollama, TokenLimit
from agentlab.runner import save_report, trial
from agentlab.sandbox import Backend, Runtime
from agentlab.snapshot import snapshot
from agentlab.tasks import Agent, TaskSpec, discover

ROOT = Path(__file__).resolve().parents[1]
TASKS = {t.spec.id: t for t in discover(ROOT) if t.workshop}


@pytest.mark.parametrize("second", ["fixed", "same", "limit"])
def test_blind_replay_after_submission(tmp_path, monkeypatch, second):
    task = TASKS["workshop-page"]
    cases = Cases.load(task)
    calls = []

    def chat(self, messages, schema, timeout):
        assert "evaluate" not in calls
        assert "one-page" not in str(messages)
        calls.append("chat")
        if len(calls) > 1 and second == "limit":
            raise TokenLimit({"prompt_eval_count": 200, "eval_count": 1536})
        return {"content": "fixed" if len(calls) > 1 and second == "fixed" else "wrong"}, {}

    def execute(self, payload, limits, seconds):
        stage = payload["stage"]
        calls.append(stage)
        if stage == "preview":
            assert payload["example"] == {"input": [20, 10], "expected": 2}
            assert "contract" not in payload and "regression" not in payload
            result = {"passed": False, "problem": "wrong answer"}
        elif stage == "agent":
            result = payload["replacement"]
        else:
            assert stage == "evaluate"
            correct = payload["files"]["src/page.js"] == "fixed\n"
            result = {
                g: [case["expected"] if correct else -1 for case in getattr(cases, g)]
                for g in ("contract", "regression")
            }
        return {"result": result, "node": "v22.15.0"}

    monkeypatch.setattr(Backend, "execute", execute)
    monkeypatch.setattr(Ollama, "chat", chat)
    row = trial(
        Backend(ROOT, Runtime.DOCKER, "test"),
        task,
        snapshot(task),
        Ollama("local:3b", "a" * 64, 60),
        1,
        tmp_path,
        strategy=Strategy.FEEDBACK,
    )
    assert not row["errors"]
    assert row["initial"]["outcome"] == "failed"
    assert row["initial"]["checks"]["contract"]["passed"] == 0
    assert row["outcome"] == ("solved" if second == "fixed" else "failed")
    assert calls[:3] == ["chat", "preview", "chat"]
    assert calls.count("evaluate") == (2 if second == "fixed" else 1)
    if second == "fixed":
        save_report(
            tmp_path,
            {
                "suite": "workshop",
                "model": {"name": "local:3b"},
                "solved": 1,
                "trials": [row],
                "runtime": "docker",
            },
        )
        assert "0 → 4/4" in (tmp_path / "report.md").read_text(encoding="utf-8")
    if second == "limit":
        assert row["checks"] is None and "generation_limit" in row and "agent" not in calls


@pytest.mark.parametrize("done", [True, False])
def test_incomplete_response_never_reaches_worker(tmp_path, monkeypatch, done):
    task = TASKS["workshop-tests"]

    def response(*args):
        return {"done": done, "done_reason": "length", "eval_count": 1536, "prompt_eval_count": 200}

    monkeypatch.setattr("agentlab.ollama.request", response)
    monkeypatch.setattr(Backend, "execute", lambda *args: pytest.fail("incomplete code"))
    row = trial(
        Backend(ROOT, Runtime.DOCKER, "test"),
        task,
        snapshot(task),
        Ollama("local:3b", "a" * 64, 60),
        1,
        tmp_path,
        strategy=Strategy.DIRECT,
    )
    assert row["checks"] is None and row["patch"] is None
    if not done:
        assert row["outcome"] == "error" and "Abgebrochene Modellantwort" in row["errors"][0]
        return
    assert row["outcome"] == "failed" and not row["errors"]
    row.update(usage(tmp_path / row["trace"]))
    assert row["output_tokens"] == 1536
    summary = summarize([row])
    assert (
        summary["evaluated"] == 1
        and summary["scored"] == 0
        and summary["failures"] == {"Tokenlimit": 1}
    )
    save_report(
        tmp_path,
        {
            "suite": "workshop",
            "model": {"name": "local:3b"},
            "solved": 0,
            "trials": [row],
            "runtime": "docker",
        },
    )
    assert "Tokenlimit" in (tmp_path / "report.md").read_text(encoding="utf-8")


@pytest.fixture
def local(tmp_path):
    (tmp_path / ".agentlab").mkdir()
    return Backend(tmp_path, Runtime.LOCAL, None)


def test_targets_and_origin():
    assert len(TASKS) == 7
    task = TASKS["workshop-filters"]
    with pytest.raises(ValueError, match="Zieldateien"):
        TaskSpec.model_validate({**task.spec.model_dump(), "targets": ["../checks/contract.json"]})
    with pytest.raises(ValueError, match="--repo"):
        snapshot(task, ROOT)


@pytest.mark.parametrize("task", TASKS.values(), ids=TASKS.keys())
def test_controls_and_public_example(task, local, tmp_path):
    source = snapshot(task)
    cases = Cases.load(task)
    assert set(source.files) == set(task.spec.targets)
    assert cases.inputs().keys() == {"contract", "regression"}
    assert cases.inputs()["contract"] == [case["input"] for case in cases.contract]
    for agent in Agent:
        row = trial(local, task, source, agent, 1, tmp_path)
        assert not row["errors"], row
        assert row["outcome"] == ("solved" if agent == Agent.REFERENCE else "failed")
        if agent == Agent.REFERENCE:
            diff = (tmp_path / row["patch"]).read_text(encoding="utf-8")
            for path in task.spec.targets:
                assert f"+++ b/{path}" in diff
    files = {
        path: (task.folder / "solutions/reference" / path).read_text(encoding="utf-8")
        for path in task.spec.targets
    }
    payload = {**task.worker_options, "files": files}

    def execute(stage, **kwargs):
        return local.execute({**payload, "stage": stage, **kwargs}, task.spec.limits, 10)["result"]

    assert not execute("diagnose")["issues"]
    assert execute("preview", example=cases.contract[0])["passed"]


def test_rejects_mutation_and_wrong_type(local):
    task = TASKS["workshop-tags"]
    payload = {
        **task.worker_options,
        "stage": "evaluate",
        "contract": [[["AI"]]],
        "regression": [],
        "files": {"src/tags.js": 'export function uniqueTags(tags) { tags.pop(); return ["AI"] }'},
    }
    actual = local.execute(payload, task.spec.limits, 10)["result"]
    assert actual["contract"] == [{"error": "Input changed"}]
    cases = Cases([{"id": "number", "input": [], "expected": 1}], [], True)
    result = cases.grade({"contract": [True], "regression": []})
    assert result["contract"]["passed"] == 0


@pytest.mark.parametrize("strategy", list(Strategy))
def test_multifile_chat(monkeypatch, tmp_path, strategy):
    task = TASKS["workshop-filters"]
    source = snapshot(task)
    calls = []

    def chat(self, messages, schema, timeout):
        assert timeout > 0
        prompt = json.dumps(messages)
        assert "F1-Score" not in prompt and "x=5" not in prompt and "roundtrip" not in prompt
        if schema:
            return {"steps": ["Edit both modules"]}, {}
        path = task.spec.targets[len(calls)]
        assert path in messages[-1]["content"]
        calls.append(path)
        return {"content": source.files[path]}, {}

    def execute(self, payload, limits, seconds):
        assert "contract" not in payload and "regression" not in payload
        if payload["stage"] == "diagnose":
            return {"result": {"issues": [], "symbols": []}}
        assert payload["stage"] == "preview"
        assert payload["example"] == {
            "input": ["encode", ["AI", "C++"]],
            "expected": "tag=AI&tag=C%2B%2B",
        }
        return {"result": {"passed": True}}

    monkeypatch.setattr(Ollama, "chat", chat)
    monkeypatch.setattr(Backend, "execute", execute)
    result = generate(
        Ollama("local:3b", "a" * 64, 60),
        Backend(ROOT, Runtime.DOCKER, "test"),
        task,
        source,
        tmp_path / "events.jsonl",
        strategy,
    )
    assert result == source.files
    assert calls == task.spec.targets
