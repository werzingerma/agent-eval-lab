import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from agentlab.cli import app
from agentlab.ollama import Ollama
from agentlab.tasks import discover

ROOT = Path(__file__).resolve().parents[1]
ARGS = ["run", "--runtime", "docker", "--model", "small:3b"]
cli = CliRunner()


@pytest.fixture
def lab(tmp_path, monkeypatch):
    shutil.copytree(ROOT / "tasks", tmp_path / "tasks")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("agentlab.cli.resolve_image", lambda: "test")
    return discover(tmp_path)[0]


def service(monkeypatch, replies):
    calls = []

    def request(path, seconds, body=None):
        if path == "/api/tags":
            return {"models": [{"name": "small:3b", "digest": "a" * 64}]}
        assert path == "/api/chat" and seconds > 0
        calls.append(json.loads(json.dumps(body)))
        reply = replies.pop(0)
        raw = json.dumps(reply) if "format" in body else "```js\n" + reply["content"] + "\n```"
        return {"message": {"content": raw}, "done": True, "eval_count": 11}

    monkeypatch.setattr("agentlab.ollama.request", request)
    return calls


def report():
    path = next(Path("runs").glob("*/report.json"))
    data = json.loads(path.read_bytes())
    row = data["trials"][0]
    trace = (path.parent / row["trace"]).read_text(encoding="utf-8")
    return path.parent, data, row, [json.loads(line) for line in trace.splitlines()]


@pytest.mark.parametrize(
    "args",
    [
        ["run", "--model", "small:3b"],
        [*ARGS, "--agents", "partial"],
        [*ARGS, "--agent-seconds", "0"],
        ["run", "--runtime", "docker", "--model", "remote:cloud"],
        ["run", "--runtime", "docker", "--model", "https://example.org"],
    ],
)
def test_model_requires_local_ollama_and_docker(lab, args):
    assert cli.invoke(app, args).exit_code == 2
    assert not Path("runs").exists()


def test_selection_rejected_before_execution(lab, monkeypatch):
    service(monkeypatch, [{"paths": ["../checks/contract.json"]}])
    result = cli.invoke(app, ARGS)
    assert result.exit_code == 1
    _, _, row, events = report()
    assert "Dateiauswahl" in row["errors"][0]
    assert row["outcome"] == "error" and not row["patch"]
    assert events[-1]["action"] == "response"


def test_repair_then_wrong_solution_is_a_valid_measurement(lab, monkeypatch):
    # No control or reference file is needed to run the model.
    shutil.rmtree(lab.folder / "solutions")
    calls = service(
        monkeypatch,
        [{"paths": ["data/expansion.json"]}, {"content": "bad draft"}, {"content": "final draft"}],
    )
    stages = []

    def docker(image, limits, seconds, command, payload):
        data = json.loads(payload)
        stages.append(data["stage"])
        if data["stage"] == "preview":
            assert set(data) == {"stage", "files"}
            assert data["files"]["src/release.js"] == "bad draft\n"
            result = {"passed": False, "problem": "Invalid syntax"}
        elif data["stage"] == "agent":
            result = data["replacement"]
        else:
            assert data["files"]["src/release.js"] == "final draft\n"
            result = {"contract": [None] * 12, "regression": [["wrong"]] * 298}
        return json.dumps({"result": result, "node": "v22.15.0"}).encode()

    monkeypatch.setattr("agentlab.sandbox.docker_run", docker)
    result = cli.invoke(app, ARGS)
    assert result.exit_code == 0, result.output
    assert stages == ["preview", "agent", "evaluate"]
    assert "Invalid syntax" in calls[-1]["messages"][-1]["content"]
    assert "k nearest neighbors" in calls[1]["messages"][-1]["content"]
    assert "probe-022" not in str(calls) and "expected_failures" not in str(calls)
    folder, data, row, events = report()
    assert data["model"]["digest"] == "a" * 64 and data["calibrated"] is None
    assert data["solved"] == 0 and row["outcome"] == "failed" and not row["errors"]
    assert "+final draft" in (folder / row["patch"]).read_text(encoding="utf-8")
    assert [e["action"] for e in events].count("write_file") == 2
    assert events[-1]["action"] == "submit"
    assert row["trace"] in (folder / "report.md").read_text(encoding="utf-8")


def test_token_limit_is_an_error(lab, monkeypatch):
    monkeypatch.setattr(
        "agentlab.ollama.request", lambda *args: {"done": True, "done_reason": "length"}
    )
    with pytest.raises(ValueError, match="Tokenlimit"):
        Ollama("small:3b", "a" * 64, 60).chat([], {}, 1)


def test_refuse_remote_model_alias(lab, monkeypatch):
    monkeypatch.setattr(
        "agentlab.ollama.request",
        lambda *args: {
            "models": [{"name": "small:3b", "remote_host": "example.org", "digest": "b" * 64}]
        },
    )
    assert cli.invoke(app, ARGS).exit_code == 2
    assert not Path("runs").exists()
