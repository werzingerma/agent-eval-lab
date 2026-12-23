import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from agentlab.cli import app
from agentlab.tasks import discover

ROOT = Path(__file__).resolve().parents[1]
cli = CliRunner()


@pytest.fixture
def lab(monkeypatch, tmp_path):
    shutil.copytree(ROOT / "tasks", tmp_path / "tasks")
    shutil.copytree(ROOT / "node_modules", tmp_path / "node_modules")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def report(root):
    paths = list(root.glob("runs/*/report.json"))
    assert len(paths) == 1
    return paths[0].parent, json.loads(paths[0].read_text(encoding="utf-8"))


def test_catalog(lab):
    assert "wiki-search-001" in cli.invoke(app, ["list"]).output
    result = cli.invoke(app, ["show", "wiki-search-001"])
    assert result.exit_code == 0
    assert "F1-Score" in result.output
    assert "a146793" in result.output
    assert cli.invoke(app, ["show", "unknown"]).exit_code == 2


@pytest.mark.parametrize(
    "args",
    [
        ["--suite", "unknown"],
        ["--agents", "noop,noop"],
        ["--agents", "unknown"],
        ["--repeat", "0"],
        ["--repeat", "101"],
    ],
)
def test_bad_arguments(lab, args):
    result = cli.invoke(app, ["run", *args])
    assert result.exit_code == 2
    assert not (lab / "runs").exists()


def test_calibration_and_repeat(lab):
    task = discover(lab)[0]
    target = task.folder / "fixture/src/release.js"
    original = target.read_bytes()
    result = cli.invoke(app, ["run", "--repeat", "2"])
    assert result.exit_code == 0, result.output
    folder, data = report(lab)
    assert data["calibrated"]
    assert (folder / "report.md").is_file()
    assert len(data["trials"]) == 6
    assert len(list(folder.glob("*.patch"))) == 4
    for i, trial in enumerate(data["trials"]):
        assert trial["attempt"] == i // 3 + 1
        assert trial["agent"] == ["noop", "partial", "reference"][i % 3]
        assert trial["outcome"] == ["failed", "failed", "solved"][i % 3]
        assert trial["checks"]["contract"]["passed"] == [6, 7, 12][i % 3]
        assert trial["checks"]["regression"]["passed"] == [291, 292, 298][i % 3]
        if trial["agent"] == "noop":
            assert trial["patch"] is None
        else:
            assert "+++ b/src/release.js" in (folder / trial["patch"]).read_text(encoding="utf-8")
    assert target.read_bytes() == original
    assert not list((lab / ".agentlab").iterdir())


def test_same_score_different_failures(lab):
    path = discover(lab)[0].folder / "task.yaml"
    spec = yaml.safe_load(path.read_text(encoding="utf-8"))
    spec["expected_failures"]["partial"]["contract"][0] = "example"
    path.write_text(yaml.safe_dump(spec), encoding="utf-8")
    result = cli.invoke(app, ["run", "--agents", "partial"])
    assert result.exit_code == 1
    _, data = report(lab)
    assert not data["calibrated"]
    assert "whitespace" in data["trials"][0]["errors"][0]


def test_timeout_is_not_a_wrong_answer(lab, monkeypatch):
    monkeypatch.setattr("agentlab.cli.check_runtime", lambda root: "v22.15.0")

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("node", kwargs["timeout"])

    monkeypatch.setattr("agentlab.runner.subprocess.run", timeout)
    result = cli.invoke(app, ["run", "--agents", "noop"])
    assert result.exit_code == 1
    _, data = report(lab)
    trial = data["trials"][0]
    assert trial["outcome"] == "error" and trial["checks"] is None
    assert not list((lab / ".agentlab").iterdir())


def test_duplicate_checks_block_run(lab):
    path = discover(lab)[0].folder / "checks/contract.json"
    cases = json.loads(path.read_text(encoding="utf-8"))
    cases[-1] = cases[0]
    path.write_text(json.dumps(cases), encoding="utf-8")
    result = cli.invoke(app, ["run", "--agents", "reference"])
    assert result.exit_code == 1
    _, data = report(lab)
    assert "Doppelte Fall-ID" in data["trials"][0]["errors"][0]


def test_invalid_manifest(lab):
    path = discover(lab)[0].folder / "task.yaml"
    with path.open("a", encoding="utf-8") as file:
        file.write("unknown_field: 1\n")
    assert cli.invoke(app, ["run"]).exit_code == 2
    assert not (lab / "runs").exists()
