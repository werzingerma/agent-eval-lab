"""Run one stage in a fresh Docker container or an explicit local process."""

import json
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from uuid import uuid4

from .tasks import Limits

IMAGE = "agentlab-node:phase10"
WORKER = Path(__file__).with_name("worker.mjs")


class Runtime(StrEnum):
    LOCAL = "local"
    DOCKER = "docker"


def resolve_image() -> str:
    if not shutil.which("docker"):
        raise ValueError("Docker CLI fehlt. Für den Docker-Modus wird eine Linux-Engine benötigt.")
    result = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Os}} {{.Id}}", IMAGE],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if result.returncode:
        raise ValueError(
            f"Docker-Engine und Image prüfen. Build mit docker build -t {IMAGE} .\n{result.stderr[:500]}"
        )
    parts = result.stdout.strip().split()
    if len(parts) != 2 or parts[0] != "linux" or not re.fullmatch("sha256:[0-9a-f]{64}", parts[1]):
        raise ValueError("Ein Linux-Image mit gültiger ID wird benötigt.")
    return parts[1]


def docker_command(
    name: str, image: str, limits: Limits, seconds: float, command: list[str]
) -> list[str]:
    ram = f"{limits.memory_mb}m"
    # The in-container timer also ends the process if the host CLI disappears.
    return [
        "docker",
        "run",
        "--rm",
        "--init",
        "--interactive",
        "--pull=never",
        "--name",
        name,
        "--label",
        "agentlab.sandbox=true",
        "--network=none",
        "--read-only",
        "--user=1000:1000",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true",
        "--log-driver=none",
        "--pids-limit",
        str(limits.pids),
        "--cpus",
        str(limits.cpus),
        "--memory",
        ram,
        "--memory-swap",
        ram,
        "--tmpfs",
        "/lab/work:rw,nosuid,nodev,noexec,size=16m,mode=0700,uid=1000,gid=1000",
        "--entrypoint",
        "/usr/bin/timeout",
        image,
        "--kill-after=1",
        f"{seconds:.3f}s",
        *command,
    ]


def docker_run(
    image: str, limits: Limits, seconds: float, command: list[str], payload: bytes
) -> bytes:
    name = "agentlab-" + uuid4().hex
    args = docker_command(name, image, limits, seconds, command)
    try:
        proc = subprocess.run(
            args, input=payload, capture_output=True, timeout=seconds, check=False
        )
        if proc.returncode:
            raise RuntimeError(
                f"Docker-Exit {proc.returncode}: {proc.stderr[:1200].decode(errors='replace')}"
            )
        return proc.stdout
    except BaseException as exc:
        # Killing the client alone may leave a container running.
        # Docker's --rm may already be removing the same container. Wait for
        # confirmation before propagating the original timeout or interruption.
        for delay in (0, 0.1, 0.2, 0.4, 0.8, 1.6):
            if delay:
                time.sleep(delay)
            cleanup = subprocess.run(
                ["docker", "rm", "--force", name], capture_output=True, timeout=10, check=False
            )
            if cleanup.returncode == 0 or b"No such container" in cleanup.stderr:
                raise
            if (
                b"removal of container" not in cleanup.stderr
                or b"already in progress" not in cleanup.stderr
            ):
                break
        raise RuntimeError(
            f"Aufräumen von {name} fehlgeschlagen: {cleanup.stderr[:400]!r}"
        ) from exc


@dataclass(frozen=True)
class Backend:
    root: Path
    runtime: Runtime
    image: str | None = None

    def execute(self, payload: dict, limits: Limits, seconds: float) -> dict:
        if seconds <= 0.01:
            raise TimeoutError("Zeitbudget für den Versuch aufgebraucht")
        data = json.dumps(payload, ensure_ascii=False).encode()
        if self.runtime == Runtime.DOCKER:
            if not self.image:
                raise ValueError("Docker-Image fehlt")
            # Fixed command only. Bound output before it crosses the container boundary.
            command = ["bash", "-o", "pipefail", "-c", "node /lab/worker.mjs 2>&1 | head -c 262145"]
            raw = docker_run(self.image, limits, seconds, command, data)
            if len(raw) > 262144:
                raise ValueError("Ausgabe des Workers über 256 KiB")
        else:
            with tempfile.TemporaryDirectory(dir=self.root / ".agentlab") as work:
                proc = subprocess.run(
                    ["node", str(WORKER)],
                    cwd=work,
                    input=data,
                    capture_output=True,
                    timeout=seconds,
                    check=False,
                )
                if proc.returncode:
                    raise RuntimeError(
                        f"Node beendet mit {proc.returncode}: {proc.stderr[:1200].decode(errors='replace')}"
                    )
                raw = proc.stdout
        response = json.loads(raw)
        if (
            not isinstance(response, dict)
            or not isinstance(response.get("node"), str)
            or "result" not in response
        ):
            raise ValueError("Ungültige Worker-Antwort")
        return response
