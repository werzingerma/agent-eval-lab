import json
import shutil
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from agentlab.cli import app
from agentlab.sandbox import Backend, Runtime, docker_run
from agentlab.snapshot import BASE_FILES, TARGET, snapshot
from agentlab.tasks import Limits, discover

ROOT = Path(__file__).resolve().parents[1]
LIMITS = Limits(cpus=1.0, memory_mb=256, pids=64)


@pytest.fixture
def task(tmp_path, monkeypatch):
    shutil.copytree(ROOT / "tasks", tmp_path / "tasks")
    monkeypatch.chdir(tmp_path)
    return discover(tmp_path)[0]


def test_snapshot_allowlist_and_integrity(task):
    fixture = task.folder / "fixture"
    (fixture / ".env").write_bytes(b"private")
    assert set(snapshot(task).files) == {*BASE_FILES, TARGET}
    (fixture / TARGET).write_bytes(b"modified")
    result = CliRunner().invoke(app, ["run"])
    assert result.exit_code == 2 and "Prüfsumme" in result.output
    assert not Path("runs").exists()


def test_missing_git_commit_never_uses_fixture(task, tmp_path):
    result = CliRunner().invoke(app, ["run", "--repo", str(tmp_path)])
    assert result.exit_code == 2 and task.spec.commit in result.output
    assert not Path("runs").exists()


def test_missing_docker_never_runs_locally(task, monkeypatch):
    monkeypatch.setattr("agentlab.sandbox.shutil.which", lambda _: None)
    result = CliRunner().invoke(app, ["run", "--runtime", "docker"])
    assert result.exit_code == 2 and "Docker CLI fehlt" in result.output
    assert not Path("runs").exists()


def test_only_solution_crosses_stages(task, monkeypatch):
    calls = []

    def worker(image, limits, seconds, command, payload):
        data = json.loads(payload)
        calls.append((data, seconds))
        # Deliberately return an incomplete evaluation.
        result = data.get("replacement", {})
        return json.dumps({"node": "v22.15.0", "result": result}).encode()

    monkeypatch.setattr("agentlab.cli.resolve_image", lambda: "test-image")
    monkeypatch.setattr("agentlab.sandbox.docker_run", worker)
    result = CliRunner().invoke(app, ["run", "--agents", "partial", "--runtime", "docker"])
    assert result.exit_code == 1
    (first, t1), (second, t2) = calls
    assert 0 < t2 < t1 <= task.spec.timeout_seconds
    assert set(first) == {"stage", "files", "prompt", "replacement"}
    assert first["stage"] == "agent" and first["files"] == snapshot(task).files
    assert set(second) == {"stage", "files", "contract", "regression"}
    assert second["stage"] == "evaluate"
    assert second["files"] == {**first["files"], TARGET: first["replacement"]}
    assert all(set(c) == {"query", "profile", "before", "emptyIndex"} for c in second["contract"])
    assert all(isinstance(q, str) for q in second["regression"])
    report = json.loads(next(Path("runs").glob("*/report.json")).read_bytes())
    row = report["trials"][0]
    assert report["image"] == "test-image" and report["runtime"] == "docker"
    assert row["limits"] == LIMITS.model_dump()
    assert row["outcome"] == "error" and row["errors"][0].startswith("evaluate:")


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired("docker", 2), KeyboardInterrupt()])
def test_cleanup_targets_only_own_container(monkeypatch, error):
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        if args[1] == "run":
            raise error
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(type(error)):
        docker_run("test-image", LIMITS, 2, ["node"], b"")
    start, cleanup = calls
    name = start[start.index("--name") + 1]
    assert name.startswith("agentlab-")
    assert cleanup == ["docker", "rm", "--force", name]
    assert {"--network=none", "--rm", "--read-only", "--cap-drop=ALL"} <= set(start)
    assert not {"--mount", "--volume", "-v", "--privileged"} & set(start)


@pytest.mark.parametrize("scenario", ["removed", "stuck", "daemon_error"])
def test_cleanup_racing_auto_remove(monkeypatch, scenario):
    calls = []

    def run(args, **kwargs):
        if args[1] == "run":
            raise subprocess.TimeoutExpired("docker", 2)
        calls.append(args)
        error = b"removal of container: removal already in progress"
        if scenario == "removed" and len(calls) > 1:
            error = b"No such container"
        if scenario == "daemon_error":
            error = b"Cannot connect to the Docker daemon"
        return subprocess.CompletedProcess(args, 1, stderr=error)

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr("agentlab.sandbox.time.sleep", lambda seconds: None)
    with pytest.raises(subprocess.TimeoutExpired if scenario == "removed" else RuntimeError):
        docker_run("test-image", LIMITS, 2, ["node"], b"")
    assert len(calls) == {"removed": 2, "stuck": 6, "daemon_error": 1}[scenario]
    assert all(call == calls[0] for call in calls)


def test_exhausted_budget_starts_no_process(tmp_path):
    with pytest.raises(TimeoutError):
        Backend(tmp_path, Runtime.DOCKER).execute({}, LIMITS, 0)
