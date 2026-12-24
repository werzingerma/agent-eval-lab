import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from agentlab.cli import app
from agentlab.coding import Strategy, generate
from agentlab.ollama import Ollama
from agentlab.sandbox import Backend, Runtime
from agentlab.snapshot import snapshot
from agentlab.tasks import discover

ROOT = Path(__file__).resolve().parents[1]
MODEL = Ollama("small:1", "a" * 64, 60)


@pytest.fixture
def lab(tmp_path, monkeypatch):
    shutil.copytree(ROOT / "tasks", tmp_path / "tasks")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("agentlab.cli.resolve_image", lambda: "image")
    monkeypatch.setattr(Ollama, "connect", staticmethod(lambda *args: MODEL))
    return discover(tmp_path)[0]


def simulate(monkeypatch, pass_after=None):
    calls = []

    def chat(self, messages, schema, timeout):
        assert 0 < timeout <= 60
        assert "expected_failures" not in str(messages) and "probe-022" not in str(messages)
        if schema:
            key = schema["required"][0]
            calls.append(key)
            return {key: ["src/keyword.js"] if key == "paths" else ["Use the search module"]}, {}
        calls.append("draft")
        return {"content": "draft" + str(len(calls))}, {"eval_count": 11}

    def execute(self, payload, limits, seconds):
        assert self.runtime == Runtime.DOCKER
        calls.append(payload["stage"])
        if payload["stage"] == "diagnose":
            assert set(payload) == {"stage", "files", "prompt"}
            result = {"issues": [], "symbols": [], "snippets": []}
        elif payload["stage"] == "preview":
            assert set(payload) == {"stage", "files"}
            result = {"passed": calls.count("preview") == pass_after, "problem": "bad import"}
        elif payload["stage"] == "agent":
            result = payload["replacement"]
        else:
            assert len(payload["contract"]) == 12 and len(payload["regression"]) == 298
            result = {"candidateError": "TypeError: sample"}
        return {"result": result, "node": "v22.15.0"}

    monkeypatch.setattr(Ollama, "chat", chat)
    monkeypatch.setattr(Backend, "execute", execute)
    return calls


def test_all_strategies_are_independent(lab, monkeypatch):
    calls = simulate(monkeypatch)
    result = CliRunner().invoke(
        app, ["compare", "--model", "small", "--all-strategies", "--repeat", "1"]
    )
    assert result.exit_code == 0, result.output
    data = json.loads(next(Path("runs").glob("*/comparison.json")).read_bytes())
    assert data["planned"] == data["completed"] == 6
    assert [v["strategy"] for v in data["models"]] == [s.value for s in Strategy]
    assert [v["trials"][0]["repairs"] for v in data["models"]] == [0, 0, 1, 3, 3, 3]
    assert len({v["folder"] for v in data["models"]}) == 6
    assert [v["summary"]["scored"] for v in data["models"]] == [0] * 6
    assert calls == (
        ["draft", "agent", "evaluate"]
        + ["paths", "draft", "agent", "evaluate"]
        + ["paths", "draft", "preview", "draft", "agent", "evaluate"]
        + ["paths", "draft"]
        + ["preview", "draft"] * 3
        + ["agent", "evaluate"]
        + ["paths", "steps", "draft"]
        + ["preview", "draft"] * 3
        + ["agent", "evaluate"]
        + ["paths", "draft", "diagnose"]
        + ["preview", "draft", "diagnose"] * 3
        + ["agent", "evaluate"]
    )


def test_stops_on_first_passing_example(lab, monkeypatch, tmp_path):
    calls = simulate(monkeypatch, pass_after=2)
    trace = tmp_path / "log.jsonl"
    code = generate(
        MODEL,
        Backend(tmp_path, Runtime.DOCKER, "image"),
        lab,
        snapshot(lab),
        trace,
        Strategy.ITERATE,
    )
    assert code == "draft4\n"
    assert calls == ["paths", "draft", "preview", "draft", "preview"]
    events = [json.loads(line) for line in trace.read_bytes().splitlines()]
    assert [e["problem"] for e in events if e["action"] == "preview"] == ["bad import", None]


@pytest.mark.parametrize(
    "args",
    [
        ["run", "--strategy", "plan"],
        ["compare", "--model", "small", "--strategy", "plan", "--strategy", "plan"],
        ["compare", "--model", "small", "--all-strategies", "--strategy", "direct"],
        ["compare", "--model", "small", "--strategy", "invalid"],
    ],
)
def test_invalid_strategy_options(lab, args):
    assert CliRunner().invoke(app, args).exit_code == 2
    assert not Path("runs").exists()


def test_explicit_pair_and_single_run(lab, monkeypatch):
    simulate(monkeypatch)
    result = CliRunner().invoke(
        app,
        [
            "compare",
            "--model",
            "small",
            "--strategy",
            "inspect",
            "--strategy",
            "direct",
            "--repeat",
            "1",
        ],
    )
    assert result.exit_code == 0, result.output
    data = json.loads(next(Path("runs").glob("*/comparison.json")).read_bytes())
    assert [v["strategy"] for v in data["models"]] == ["inspect", "direct"]
    result = CliRunner().invoke(
        app, ["run", "--model", "small", "--runtime", "docker", "--strategy", "plan"]
    )
    assert result.exit_code == 0, result.output
    row = json.loads(next(Path("runs").glob("*/report.json")).read_bytes())["trials"][0]
    assert row["strategy"] == "plan"
