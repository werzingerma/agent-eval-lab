import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from agentlab.benchmark import draft_pattern, summarize, usage
from agentlab.cli import app
from agentlab.ollama import Ollama

ROOT = Path(__file__).resolve().parents[1]
ARGS = ["compare", "--model", "a:1", "--model", "b:1"]
cli = CliRunner()


@pytest.fixture
def lab(tmp_path, monkeypatch):
    shutil.copytree(ROOT / "tasks", tmp_path / "tasks")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("agentlab.cli.resolve_image", lambda: "image")
    monkeypatch.setattr(
        Ollama, "connect", staticmethod(lambda name, seconds: Ollama(name, name[0] * 64, seconds))
    )
    return tmp_path


@pytest.mark.parametrize(
    "args",
    [
        ["compare", "--model", "a:1"],
        ["compare", "--model", "a:1", "--model", "a:1"],
        ["compare", "--model", "a:1", "--model", "a:2"],
        [*ARGS, "--repeat", "0"],
        [*ARGS, "--runtime", "local"],
    ],
)
def test_preflight(lab, args):
    assert cli.invoke(app, args).exit_code == 2
    assert not (lab / "runs").exists()


def test_interleaved_trials_are_isolated_and_keep_going(lab, monkeypatch):
    order = []

    def chat(self, messages, schema, timeout):
        if schema:
            order.append(self.name)
            assert len(messages) == 2 and len(set(order)) <= 2
            if len(order) == 1:
                raise TimeoutError("stopped")
            reply = {"paths": ["src/keyword.js"]}
        else:
            reply = {"content": self.name}
        return reply, {"prompt_eval_count": 24, "eval_count": 11}

    def docker(image, limits, seconds, command, payload):
        assert image == "image"
        data = json.loads(payload)
        if data["stage"] == "preview":
            result = {"passed": order[-1] == "a:1"}
        elif data["stage"] == "agent":
            result = data["replacement"]
        else:
            assert data["files"]["src/release.js"].strip() == order[-1]
            assert len(data["contract"]) == 12 and len(data["regression"]) == 298
            result = {"candidateError": "TypeError: wrong input"}
        return json.dumps({"node": "v22.15.0", "result": result}).encode()

    monkeypatch.setattr(Ollama, "chat", chat)
    monkeypatch.setattr("agentlab.sandbox.docker_run", docker)
    result = cli.invoke(app, ARGS)
    assert result.exit_code == 1, result.output
    assert order == ["a:1", "b:1"] * 2
    path = next((lab / "runs").glob("*/comparison.json"))
    data = json.loads(path.read_bytes())
    assert data["completed"] == data["planned"] == 4
    first, second = data["models"]
    assert first["summary"]["errors"] == 1 and first["summary"]["evaluated"] == 1
    assert first["summary"]["median_input_tokens"] == 48
    assert second["summary"]["repairs"] == 2
    assert second["summary"]["median_output_tokens"] == 33
    assert second["summary"]["failures"] == {"TypeError": 2}
    assert (path.parent / "comparison.md").exists()
    for model in data["models"]:
        directory = path.parent / model["folder"]
        assert (directory / "report.md").exists()
        assert len(list(directory.glob("*.jsonl"))) == 2
        patch = directory / model["trials"][-1]["patch"]
        assert "+" + model["name"] in patch.read_text(encoding="utf-8")


def test_metrics_preserve_missing_values_and_count_test_failures():
    good = {
        "task": "wiki",
        "outcome": "solved",
        "checks": {},
        "elapsed_ms": 2000,
        "input_tokens": 10,
        "output_tokens": 5,
        "repairs": 0,
    }
    bad = {
        **good,
        "outcome": "failed",
        "elapsed_ms": 4000,
        "input_tokens": None,
        "checks": {"contract": {"failures": [{"id": "alias"}]}},
    }
    error = {"outcome": "error", "elapsed_ms": 1}
    stats = summarize([good, bad, error])
    assert stats["solve_rate"] == 0.5 and stats["errors"] == 1
    assert stats["median_ms"] == 3000 and stats["median_input_tokens"] is None
    assert stats["failures"] == {"wiki/contract/alias": 1}
    assert summarize([error])["solve_rate"] is None


def test_interrupted_trace_never_reports_partial_token_total(tmp_path):
    trace = tmp_path / "steps.jsonl"
    trace.write_text(
        '{"action":"request"}\n{"action":"response","eval_count":20}\n{"action":"request"}\n',
        encoding="utf-8",
    )
    assert usage(trace)["output_tokens"] is None


def test_draft_pattern_distinguishes_cycles_from_unchanged_submissions():
    assert draft_pattern(["one", "two", "one", "two"]) == "A → B → A → B"
    assert draft_pattern(["x", "x", "y", "z"]) == "A → A → B → C"
    assert draft_pattern([]) == ""
