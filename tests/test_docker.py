"""Opt-in integration tests for a Linux Docker Engine with cgroup v2."""

import os
import subprocess

import pytest

from agentlab.sandbox import docker_run, resolve_image
from agentlab.tasks import Limits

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
                ["docker", "ps", "-aq", "--filter", "label=agentlab.phase=02"]
            ).splitlines()
        )

    image = resolve_image()
    previous = containers()
    with pytest.raises(subprocess.TimeoutExpired):
        docker_run(image, LIMITS, 2, ["node", "-e", "setTimeout(() => {}, 15000)"], b"")
    assert containers() <= previous
