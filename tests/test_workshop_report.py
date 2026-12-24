import json
from zipfile import ZipFile

import pytest
from typer.testing import CliRunner

from agentlab.cli import app
from agentlab.tasks import WORKSHOP_TARGETS
from agentlab.workshop import combine, summarize_trials


def sample_run(root, method):
    root.mkdir()
    ok = {
        "outcome": "solved",
        "checks": {
            name: {"total": 1, "passed": 1, "failures": []} for name in ("contract", "regression")
        },
    }
    data = {
        "suite": "workshop",
        "runtime": "docker",
        "node": "v22",
        "started": "2026",
        "image": "docker-image",
        "model": {
            "name": "local:3b",
            "digest": "v1",
            "options": {"seed": 42},
            "agent_seconds": 600,
        },
        "trials": [],
    }
    for task in WORKSHOP_TARGETS:
        trace = f"{task}-ollama-001.jsonl"
        events = [{"action": "start", "strategy": method, "model": "local:3b"}]
        for i in range(1 if method == "direct" else 2):
            events.extend(
                [
                    {"action": "request"},
                    {"action": "response", "eval_count": 10, "prompt_eval_count": 50},
                    {"action": "write_file", "sha256": str(i)},
                ]
            )
        (root / trace).write_text("".join(json.dumps(e) + "\n" for e in events))
        data["trials"].append(
            {
                "strategy": method,
                "trace": trace,
                "task": task,
                "attempt": 1,
                "snapshot": {"sha256": "abc"},
                "prompt_sha256": "prompt",
                "checks_sha256": "tests",
                "timeout_seconds": 30,
                "limits": {},
                "elapsed_ms": 10,
                "errors": [],
                "initial": ok
                if method == "direct"
                else {"outcome": "failed", "candidate_error": "SyntaxError"},
                **ok,
            }
        )
    (root / "report.json").write_text(json.dumps(data))
    return data


def test_mix_zip_and_local_reports(tmp_path):
    root = tmp_path / "local"
    sample_run(root, "direct")
    folder = tmp_path / "feedback"
    sample_run(folder, "feedback")
    archive = tmp_path / "feedback.zip"
    with ZipFile(archive, "w") as z:
        for path in folder.iterdir():
            z.write(path, "run/" + path.name)
    dest = tmp_path / "results"
    args = ["workshop-report", str(root), str(archive), "--output", str(dest)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    assert (dest / "comparison.md").exists()
    data = json.loads((dest / "comparison.json").read_bytes())
    direct, feedback = [v["summary"] for v in data["variants"]]
    assert direct["gained"] == 0 and direct["output_tokens"] == 70
    assert feedback["gained"] == feedback["repairs"] == 7 and feedback["output_tokens"] == 140
    assert CliRunner().invoke(app, args).exit_code == 2


@pytest.mark.parametrize(
    "change", ["duplicate", "missing", "prompt", "checks", "model", "budget", "partial", "trace"]
)
def test_incompatible_runs(tmp_path, change):
    first = tmp_path / "a"
    second = tmp_path / "b"
    sample_run(first, "direct")
    d = sample_run(second, "direct" if change == "duplicate" else "tools")
    if change == "missing":
        d["trials"].pop()
    if change in ("prompt", "checks"):
        d["trials"][0][change + "_sha256"] = "changed"
    if change == "model":
        d["model"]["digest"] = "changed"
    if change == "budget":
        d["model"]["agent_seconds"] = 100
    if change == "partial":
        d["model"]["name"] = "other"
    if change == "trace":
        d["trials"][0]["trace"] = "../outside.jsonl"
    (second / "report.json").write_text(json.dumps(d))
    with pytest.raises(ValueError):
        combine([first, second])


def test_missing_drafts_and_errors():
    def row(initial, final):
        return {
            "initial": {"outcome": initial} if initial else None,
            "final": {"outcome": final},
            "errors": ["timeout"] if final == "error" else [],
            "repairs": 0,
            "input_tokens": None,
            "output_tokens": None,
        }

    result = summarize_trials(
        [row(None, "limit"), row("solved", "limit"), row("failed", "solved"), row(None, "error")]
    )
    assert result["paired"] == 2
    assert result["evaluated"] == 3 and result["errors"] == 1
    assert result["gained"] == result["lost"] == 1
    assert result["limits"] == 2 and result["output_tokens"] is None
