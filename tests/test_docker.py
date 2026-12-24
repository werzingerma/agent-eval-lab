"""Opt-in integration tests for a Linux Docker Engine with cgroup v2."""

import os
import subprocess
from pathlib import Path

import pytest

from agentlab.benchmark import compare
from agentlab.coding import Strategy
from agentlab.ollama import Ollama
from agentlab.runner import trial
from agentlab.sandbox import Backend, Runtime, docker_run, resolve_image
from agentlab.snapshot import snapshot
from agentlab.tasks import Limits, discover

pytestmark = pytest.mark.skipif(
    os.environ.get("AGENTLAB_DOCKER_TESTS") != "1", reason="requires built Docker image"
)
LIMITS = Limits(cpus=1.0, memory_mb=256, pids=64)


def test_isolation_and_effective_limits():
    image = resolve_image()
    probe = r"""
const assert = require('node:assert/strict')
const fs = require('node:fs')
const read = file => fs.readFileSync(file, 'utf8').trim()
const limit = key => read('/sys/fs/cgroup/' + key)
assert.equal(process.getuid(), 1000)
assert.deepEqual(Object.keys(require('node:os').networkInterfaces()), ['lo'])
const status = read('/proc/self/status')
assert.match(status, /CapEff:\s+0+\n/)
assert.match(status, /NoNewPrivs:\s+1\n/)
assert.equal(limit('memory.max'), String(256 * 1024 * 1024))
assert.equal(limit('pids.max'), '64')
const [quota, period] = limit('cpu.max').split(' ')
assert.equal(quota, period)
assert.match(read('/proc/mounts'), /^\S+ \/ \S+ ro,/m)
assert.match(read('/proc/mounts'), /^\S+ \/lab\/work tmpfs rw,/m)
for (const path of ['/var/run/docker.sock','/lab/tasks','/lab/.git','/lab/.env','marker']) {
  assert.equal(fs.existsSync(path), false, path)
}
fs.writeFileSync('marker', 'ephemeral')
console.log('ok')
"""
    for _ in range(2):
        assert docker_run(image, LIMITS, 15, ["node", "-e", probe], b"").strip() == b"ok"


def test_timeout_removes_container():
    def containers():
        return set(
            subprocess.check_output(
                ["docker", "ps", "-aq", "--filter", "label=agentlab.sandbox=true"]
            ).splitlines()
        )

    image = resolve_image()
    previous = containers()
    with pytest.raises(subprocess.TimeoutExpired):
        docker_run(image, LIMITS, 2, ["node", "-e", "setTimeout(() => {}, 15000)"], b"")
    assert containers() <= previous


@pytest.mark.parametrize("valid", [True, False])
def test_model_path_with_real_containers(tmp_path, monkeypatch, valid):
    task = discover(Path.cwd())[0]
    reference = (task.folder / "solutions/reference.js").read_text(encoding="utf-8")
    replies = [{"paths": ["src/keyword.js"]}, {"content": reference if valid else "broken ("}]
    if not valid:
        replies.append({"content": "still broken ("})
    monkeypatch.setattr(Ollama, "chat", lambda *args: (replies.pop(0), {}))
    backend = Backend(Path.cwd(), Runtime.DOCKER, resolve_image())
    row = trial(backend, task, snapshot(task), Ollama("mock", "a" * 64, 30), 1, tmp_path)
    assert not replies and not row["errors"], row
    if valid:
        assert row["outcome"] == "solved" and row["checks"]["regression"]["passed"] == 298
    else:
        assert row["outcome"] == "failed" and "SyntaxError" in row["candidate_error"]


def test_comparison_recovers_known_scores(tmp_path, monkeypatch):
    task = discover(Path.cwd())[0]
    models = [Ollama("partial", "a" * 64, 30), Ollama("reference", "b" * 64, 30)]

    def chat(self, messages, schema, timeout):
        if schema:
            return {"paths": ["data/expansion.json"]}, {}
        content = (task.folder / "solutions" / f"{self.name}.js").read_text(encoding="utf-8")
        return {"content": content}, {}

    monkeypatch.setattr(Ollama, "chat", chat)
    backend = Backend(Path.cwd(), Runtime.DOCKER, resolve_image())
    report = compare(backend, [task], models, 1, tmp_path / "comparison", None)
    partial, reference = report["models"]
    assert partial["summary"]["solve_rate"] == 0
    assert partial["summary"]["failures"]["wiki-search-001/contract/whitespace"] == 1
    assert partial["trials"][0]["checks"]["regression"]["passed"] == 292
    assert reference["summary"]["solve_rate"] == 1
    assert reference["trials"][0]["checks"]["regression"]["passed"] == 298


def test_passing_the_example_stops_repairs_but_does_not_solve_the_task(tmp_path, monkeypatch):
    task = discover(Path.cwd())[0]
    partial = (task.folder / "solutions/partial.js").read_text(encoding="utf-8")
    replies = [
        {"paths": ["src/keyword.js"]},
        {"steps": ["Use the search module"]},
        {"content": "broken ("},
        {"content": partial},
    ]

    def chat(self, messages, schema, timeout):
        if len(replies) == 1:
            assert "SyntaxError" in messages[-1]["content"]
        return replies.pop(0), {}

    monkeypatch.setattr(Ollama, "chat", chat)
    backend = Backend(Path.cwd(), Runtime.DOCKER, resolve_image())
    row = trial(
        backend,
        task,
        snapshot(task),
        Ollama("mock", "a" * 64, 30),
        1,
        tmp_path,
        strategy=Strategy.PLAN,
    )
    assert not replies and not row["errors"], row
    assert row["outcome"] == "failed"
    assert row["checks"]["contract"]["passed"] == 7
    assert row["checks"]["regression"]["passed"] == 292


def test_tools_restart_uses_snapshot_without_test_answers(tmp_path, monkeypatch):
    task = discover(Path.cwd())[0]
    source = snapshot(task)
    broken = "import {profiles} from './missing.js'\n" + source.files["src/release.js"]
    reference = (task.folder / "solutions/reference.js").read_text(encoding="utf-8")
    replies = [
        {"paths": ["src/search.js"]},
        {"content": broken},
        {"content": broken},
        {"content": reference},
    ]

    def chat(self, messages, schema, timeout):
        assert "probe-022" not in str(messages)
        if len(replies) == 2:
            assert "import { profiles } from './search.js'" in messages[-1]["content"]
        if len(replies) == 1:
            assert len(messages) == 2
            assert "First JSON array item" in messages[-1]["content"]
            assert "keywordSearch(engine, query, profile" in messages[-1]["content"]
        return replies.pop(0), {}

    monkeypatch.setattr(Ollama, "chat", chat)
    row = trial(
        Backend(Path.cwd(), Runtime.DOCKER, resolve_image()),
        task,
        source,
        Ollama("mock", "a" * 64, 30),
        1,
        tmp_path,
        strategy=Strategy.TOOLS,
    )
    assert not replies and row["outcome"] == "solved", row
